#!/usr/bin/env python3
"""A conformance probe for a models-metadata host (integrations/CONTRACT.md, rules H1-H4).

It reads a running host's listing, checks every facts descriptor (media type, digest, size, base64),
parses the facts and validates them against schemas/facts.v0.json (with jsonschema when installed,
else leniently against the grammar table), and can check the published context two ways:
--expect-context N compares the number, --check-context sends one request just over it and reports
what the host did.

    python3 probe.py http://127.0.0.1:8080 [--model ID] [--api-key KEY] [--expect-context N] [--check-context]

One JSON line per listing item: {"id", "facts", "warnings", "errors"} (plus "context_check").
Exit 0 when every item checked carries facts that verify and validate, 1 when a check fails, 2 when
no item carries describedby. Standard library only (Python 3.9+); PyYAML parses YAML facts when present.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(HERE, "..", "..", "schemas", "facts.v0.json")
GRAMMAR = os.path.join(HERE, "..", "grammar.v0.paths.tsv")
ORACLE = os.path.join(HERE, "..", "oracle")
FACTS_TYPES = ("application/json", "application/yaml")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


def get(url: str, api_key: Optional[str] = None, timeout: float = 10.0) -> Tuple[int, bytes, str]:
    """(status, body, content type) of a GET; a connection failure is status 0."""
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    if api_key:
        request.add_header("Authorization", "Bearer " + api_key)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read(), response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as error:
        return error.code, error.read(), error.headers.get("Content-Type", "") if error.headers else ""
    except (urllib.error.URLError, OSError) as error:
        return 0, str(error).encode("utf-8"), ""


def post(url: str, body: Dict[str, Any], api_key: Optional[str] = None, timeout: float = 120.0) -> Tuple[int, Any]:
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    if api_key:
        request.add_header("Authorization", "Bearer " + api_key)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            status = response.status
    except urllib.error.HTTPError as error:
        raw, status = error.read(), error.code
    except (urllib.error.URLError, OSError) as error:
        return 0, str(error)
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw.decode("utf-8", "replace")


def listing_url(base: str) -> List[str]:
    """The URLs that may serve the listing, most likely first."""
    base = base.rstrip("/")
    if base.endswith("/v1"):
        return [base + "/models"]
    return [base + "/v1/models", base + "/models"]


def read_listing(base: str, api_key: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], str, List[str]]:
    """(listing, the URL it came from, errors)."""
    errors = []
    for url in listing_url(base):
        status, body, _ = get(url, api_key)
        if status == 200:
            try:
                doc = json.loads(body)
            except ValueError:
                errors.append("%s: the body is not JSON" % url)
                continue
            if isinstance(doc, dict) and isinstance(doc.get("data"), list):
                return doc, url, []
            errors.append("%s: no data array" % url)
        else:
            errors.append("%s: HTTP %d" % (url, status))
    return None, "", errors


def media_type(descriptor: Dict[str, Any]) -> str:
    value = descriptor.get("mediaType")
    return value.split(";")[0].strip().lower() if isinstance(value, str) else ""


def facts_descriptors(item: Any) -> List[Dict[str, Any]]:
    described = item.get("describedby") if isinstance(item, dict) else None
    if not isinstance(described, list):
        return []
    return [d for d in described if isinstance(d, dict) and media_type(d) in FACTS_TYPES]


def same_origin(a: str, b: str) -> bool:
    x, y = urlsplit(a), urlsplit(b)
    return (x.scheme, x.netloc) == (y.scheme, y.netloc)


def read_bytes(descriptor: Dict[str, Any], listing_from: str, api_key: Optional[str]) -> Tuple[Optional[bytes], List[str]]:
    """The descriptor's bytes and the errors found on the way (H4): inline data first, else its first URL."""
    errors = []
    digest, size = descriptor.get("digest"), descriptor.get("size")
    if not (isinstance(digest, str) and DIGEST.match(digest)):
        errors.append("describedby: digest %r is not sha256:<64 lowercase hex>" % (digest,))
    if not (isinstance(size, int) and not isinstance(size, bool) and size >= 0):
        errors.append("describedby: size %r is not a non-negative integer" % (size,))
    data = None
    if "data" in descriptor:
        try:
            data = base64.b64decode(descriptor["data"], validate=True)
        except (ValueError, TypeError) as error:
            errors.append("describedby: data is not base64 (%s)" % error)
            return None, errors
    else:
        errors.append("describedby: no inline data (H4 asks for the bytes inline)")
        urls = [u for u in descriptor.get("urls") or [] if isinstance(u, str)]
        if not urls:
            errors.append("describedby: neither data nor urls")
            return None, errors
        status, data, _ = get(urls[0], api_key if same_origin(urls[0], listing_from) else None)
        if status != 200:
            errors.append("describedby: %s answered HTTP %d" % (urls[0], status))
            return None, errors
    if isinstance(size, int) and len(data) != size:
        errors.append("describedby: size says %d, the bytes are %d" % (size, len(data)))
    if isinstance(digest, str) and digest.startswith("sha256:"):
        actual = "sha256:" + hashlib.sha256(data).hexdigest()
        if actual != digest:
            errors.append("describedby: digest says %s, the bytes hash to %s" % (digest, actual))
    return data, errors


def parse(data: bytes, kind: str) -> Tuple[Any, List[str]]:
    text = data.decode("utf-8", "replace")
    if kind == "application/yaml":
        try:
            import yaml  # type: ignore
        except ImportError:
            return None, ["facts: YAML, and PyYAML is not installed here"]
        try:
            return yaml.safe_load(text), []
        except yaml.YAMLError as error:
            return None, ["facts: not YAML (%s)" % error]
    try:
        return json.loads(text), []
    except ValueError as error:
        return None, ["facts: not JSON (%s)" % error]


def validate(doc: Any) -> Tuple[List[str], List[str]]:
    """(errors, warnings): the schema when jsonschema is installed, else the grammar leniently."""
    if not isinstance(doc, dict):
        return ["facts: not an object"], []
    errors = []
    if doc.get("layer") != "provider":
        errors.append("facts: layer is %r, a host publishes the provider layer (H2)" % (doc.get("layer"),))
    try:
        from jsonschema import Draft202012Validator  # type: ignore
    except ImportError:
        Draft202012Validator = None
    if Draft202012Validator is not None and os.path.isfile(SCHEMA):
        from jsonschema.exceptions import best_match  # type: ignore
        with open(SCHEMA, encoding="utf-8") as handle:
            schema = json.load(handle)
        for error in sorted(Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(e.path)):
            if error.context:  # a section is anyOf [object, null]: report the branch that came closest
                error = best_match(error.context) or error
            where = ".".join(str(p) for p in error.absolute_path) or "(document)"
            errors.append("facts: %s: %s" % (where, error.message))
        return errors, []
    if os.path.isfile(GRAMMAR) and os.path.isdir(ORACLE):
        sys.path.insert(0, ORACLE)
        try:
            from oracle import Grammar  # type: ignore
        finally:
            sys.path.remove(ORACLE)
        warnings = ["facts: %s: %s" % (w["path"], w["message"]) for w in Grammar.load(GRAMMAR).check(doc)]
        return errors + warnings, ["validated against the grammar table (jsonschema is not installed)"]
    return errors, ["facts not validated: neither the schema nor the grammar is beside this probe"]


def check_item(item: Dict[str, Any], listing_from: str, api_key: Optional[str]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"id": item.get("id"), "facts": None, "warnings": [], "errors": []}
    found = facts_descriptors(item)
    if not found:
        out["errors"].append("no describedby descriptor of a facts document (H1)")
        out["missing"] = True
        return out
    descriptor = found[0]
    if media_type(descriptor) != "application/json":
        out["warnings"].append("mediaType %s: H4 asks for application/json" % media_type(descriptor))
    data, errors = read_bytes(descriptor, listing_from, api_key)
    out["errors"] += errors
    if data is None:
        return out
    doc, errors = parse(data, media_type(descriptor))
    out["errors"] += errors
    if doc is None:
        return out
    out["facts"] = doc
    errors, warnings = validate(doc)
    out["errors"] += errors
    out["warnings"] += warnings
    return out


def check_context(base: str, model: str, context: int, api_key: Optional[str] = None) -> Dict[str, Any]:
    """Send one chat request a little over the published context and report what the host did:
    enforced (an error), truncated (answered with no more prompt tokens than the context), or accepted
    (answered with more: the published number is not the served limit)."""
    words = context + max(64, context // 8)
    body = {"model": model, "max_tokens": 1, "temperature": 0,
            "messages": [{"role": "user", "content": " ".join(["hello"] * words)}]}
    url = base.rstrip("/") + ("/chat/completions" if base.rstrip("/").endswith("/v1") else "/v1/chat/completions")
    status, answer = post(url, body, api_key)
    result: Dict[str, Any] = {"sent_words": words, "status": status}
    if status == 200 and isinstance(answer, dict):
        used = (answer.get("usage") or {}).get("prompt_tokens")
        result["prompt_tokens"] = used
        if isinstance(used, int) and used > context:
            result["verdict"] = "accepted"
        else:
            result["verdict"] = "truncated"
    elif status in (400, 413, 422):
        result["verdict"] = "enforced"
        error = answer.get("error", answer) if isinstance(answer, dict) else answer
        text = error.get("message") if isinstance(error, dict) else error
        result["message"] = str(text)[:300]
    else:
        result["verdict"] = "unknown"
        result["message"] = str(answer)[:300]
    return result


def probe(base: str, model: Optional[str] = None, api_key: Optional[str] = None,
          expect_context: Optional[int] = None, context_check: bool = False,
          retrieve: bool = True) -> Tuple[int, List[Dict[str, Any]]]:
    """(exit code, one result per item checked)."""
    listing, listing_from, errors = read_listing(base, api_key)
    if listing is None:
        return 1, [{"id": None, "facts": None, "warnings": [], "errors": errors}]
    items = [i for i in listing["data"] if isinstance(i, dict) and (model is None or i.get("id") == model)]
    if model is not None and not items:
        return 1, [{"id": model, "facts": None, "warnings": [], "errors": ["%s is not in the listing" % model]}]
    results = []
    for item in items:
        result = check_item(item, listing_from, api_key)
        if retrieve and isinstance(item.get("id"), str):
            one = listing_from.rstrip("/") + "/" + quote(item["id"], safe="")
            status, body, _ = get(one, api_key)
            if status == 200:
                try:
                    single = json.loads(body)
                except ValueError:
                    single = None
                if isinstance(single, dict) and facts_descriptors(single) != facts_descriptors(item):
                    result["errors"].append("%s carries different describedby than the listing (H1)" % one)
        facts = result.get("facts")
        limit = facts.get("limit") if isinstance(facts, dict) else None
        context = limit.get("context") if isinstance(limit, dict) else None
        if expect_context is not None and context != expect_context:
            result["errors"].append("limit.context is %r, expected %d" % (context, expect_context))
        if context_check and isinstance(context, int) and context > 0:
            result["context_check"] = check_context(base, item["id"], context, api_key)
            if result["context_check"]["verdict"] == "accepted":
                result["errors"].append("the host answered %s prompt tokens, more than limit.context %d"
                                        % (result["context_check"].get("prompt_tokens"), context))
        results.append(result)
    if results and all(r.get("missing") for r in results):
        return 2, results
    return (1 if any(r["errors"] for r in results) else 0), results


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check a running host's /models listing against the "
                                                 "models-metadata host rules (integrations/CONTRACT.md).")
    parser.add_argument("base", help="the host's base URL, e.g. http://127.0.0.1:8080 or .../v1")
    parser.add_argument("--model", help="check only this listing item")
    parser.add_argument("--api-key", default=os.environ.get("PROBE_API_KEY"))
    parser.add_argument("--expect-context", type=int, help="fail unless limit.context is this number")
    parser.add_argument("--check-context", action="store_true",
                        help="send one request just over limit.context and report what the host did")
    parser.add_argument("--no-retrieve", action="store_true", help="do not compare GET /v1/models/{id}")
    args = parser.parse_args(argv)
    code, results = probe(args.base, args.model, args.api_key, args.expect_context, args.check_context,
                          retrieve=not args.no_retrieve)
    for result in results:
        result.pop("missing", None)
        print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
