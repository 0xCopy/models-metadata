"""models-metadata: follow a models listing's describedby token to its route profile, run the
profile's Arazzo workflow with Jentic's ``arazzo-runner``, and merge the layers it returns.

Holds no provider or model data: everything comes from the listing and the documents it names.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

PROFILE_MEDIA_TYPE = "application/vnd.oai.workflows+json"
LAYERS = ("model", "provider", "account")
_SOURCE_OPERATION = re.compile(r"^\$sourceDescriptions\.([A-Za-z0-9_-]+)\.(.+)$")

__all__ = ["PROFILE_MEDIA_TYPE", "LAYERS", "read_bytes", "read_json", "profile_descriptors", "fetch_verified",
           "merge", "outputs_to_layers", "effective", "run_profile", "resolve_listing"]


def _url(source: str, base: str | None = None) -> str:
    if base and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", source):
        return urllib.parse.urljoin(base, source)
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", source) and not re.match(r"^[a-zA-Z]:\\", source):
        return source
    return Path(source).resolve().as_uri()


def read_bytes(source: str) -> bytes:
    url = _url(source)
    if url.startswith("file:"):
        return Path(urllib.request.url2pathname(urllib.parse.urlparse(url).path)).read_bytes()
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 (the caller chooses the URL)
        return response.read()


def read_json(source: str) -> Any:
    return json.loads(read_bytes(source))


def profile_descriptors(listing: Any) -> list[dict[str, Any]]:
    """The profile descriptors of a listing: one ``{model, descriptor}`` per model and Arazzo descriptor."""
    found = []
    for item in (listing or {}).get("data") or []:
        for descriptor in (item or {}).get("describedby") or []:
            if str(descriptor.get("mediaType", "")).split(";")[0].strip() == PROFILE_MEDIA_TYPE:
                found.append({"model": item.get("id"), "descriptor": descriptor})
    return found


def fetch_verified(descriptor: dict[str, Any]) -> tuple[str, Any]:
    """Fetch a descriptor's document and check its size and sha256; a mismatch raises ``ValueError``."""
    urls = descriptor.get("urls") or []
    if not urls:
        raise ValueError("descriptor has no urls")
    url = urls[0]
    data = read_bytes(url)
    if "size" in descriptor and len(data) != descriptor["size"]:
        raise ValueError(f"size mismatch for {url}: descriptor {descriptor['size']}, fetched {len(data)}")
    algorithm, _, expected = str(descriptor.get("digest", "")).partition(":")
    if algorithm != "sha256" or not expected:
        raise ValueError(f"unsupported digest {descriptor.get('digest')}")
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise ValueError(f"digest mismatch for {url}: descriptor {expected}, fetched {actual}")
    return url, json.loads(data)


def merge(left: Any, right: Any) -> Any:
    """jq ``*``: objects merge recursively; anything else on the right replaces."""
    if not isinstance(left, dict) or not isinstance(right, dict):
        return copy.deepcopy(right)
    out = copy.deepcopy(left)
    for key, value in right.items():
        out[key] = merge(out[key], value) if key in out else copy.deepcopy(value)
    return out


def outputs_to_layers(outputs: dict[str, Any], declared: list[str] | None = None) -> tuple[dict[str, Any], list[str]]:
    """Workflow outputs to layers: ``provider`` is a whole layer, ``provider.limit.context`` one value in it."""
    outputs = outputs or {}
    layers: dict[str, Any] = {}
    live: list[str] = []
    for name in declared if declared is not None else list(outputs):
        layer, *path = name.split(".")
        if layer not in LAYERS:
            continue
        if name not in outputs:
            live.append(name)
            continue
        if not path:
            layers[layer] = merge(layers.get(layer, {}), outputs[name])
            continue
        node = layers.setdefault(layer, {})
        for key in path[:-1]:
            if not isinstance(node.get(key), dict):
                node[key] = {}
            node = node[key]
        node[path[-1]] = outputs[name]
    return layers, live


def effective(layers: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in LAYERS:
        if name in layers:
            out = merge(out, layers[name])
    return out


def _bare_operation_ids(document: dict[str, Any], sources: dict[str, Any]) -> dict[str, Any]:
    """arazzo-runner 0.9.6 finds operations by bare operationId only, though Arazzo requires the
    ``$sourceDescriptions.<name>.<operationId>`` form when a document has several sources. Rewrite
    that form to the bare id when exactly one source declares it; otherwise refuse, never guess."""
    owners: dict[str, list[str]] = {}
    for name, source in sources.items():
        for item in (source.get("paths") or {}).values():
            for operation in item.values() if isinstance(item, dict) else ():
                if isinstance(operation, dict) and operation.get("operationId"):
                    owners.setdefault(operation["operationId"], []).append(name)
    document = copy.deepcopy(document)
    for workflow in document.get("workflows", []):
        for step in workflow.get("steps", []):
            match = _SOURCE_OPERATION.match(step.get("operationId", ""))
            if not match:
                continue
            source, operation = match.groups()
            if owners.get(operation) != [source]:
                raise ValueError(f"step {step.get('stepId')}: {step['operationId']} is not unique across sources "
                                 f"({owners.get(operation)}); arazzo-runner cannot select it")
            step["operationId"] = operation
    return document


def run_profile(arazzo: str, workflow_id: str, *, inputs: dict[str, Any] | None = None,
                servers: dict[str, str] | None = None, http_client: Any = None) -> dict[str, Any]:
    """Run one workflow of a profile. ``servers`` maps a source description name to a server URL that
    replaces the one its OpenAPI declares (a mirror, or a loopback copy in tests)."""
    from arazzo_runner import ArazzoRunner

    base = _url(arazzo)
    document = read_json(base)
    sources = {}
    for source in document.get("sourceDescriptions", []):
        loaded = read_json(_url(source["url"], base))
        if (servers or {}).get(source["name"]):
            loaded = {**loaded, "servers": [{"url": servers[source["name"]]}]}
        sources[source["name"]] = loaded
    runnable = _bare_operation_ids(document, sources)

    def on_step_complete(**event: Any) -> None:
        steps[event["step_id"]] = bool(event.get("success"))

    steps: dict[str, bool] = {}
    runner = ArazzoRunner(arazzo_doc=runnable, source_descriptions=sources, http_client=http_client)
    runner.register_callback("step_complete", on_step_complete)
    result = runner.execute_workflow(workflow_id, inputs or {})
    workflow = next(w for w in document["workflows"] if w["workflowId"] == workflow_id)
    layers, live = outputs_to_layers(result.outputs or {}, list(workflow.get("outputs", {})))
    ordered = [{"stepId": s["stepId"], "successful": steps.get(s["stepId"], False)} for s in workflow["steps"]]
    completed = str(getattr(result.status, "value", result.status)) == "workflow_complete" and not result.error
    status = "completed" if completed and all(s["successful"] for s in ordered) else "failed"
    return {"workflow": workflow_id, "status": status, "steps": ordered, "layers": layers, "live": live,
            "effective": effective(layers)}


def resolve_listing(source: str, *, workflow: str | None = None, inputs: dict[str, Any] | None = None,
                    servers: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Every profile a listing points at: verify each descriptor, then run each of its workflows (or one)."""
    results = []
    for entry in profile_descriptors(read_json(source)):
        url, document = fetch_verified(entry["descriptor"])
        ids = [workflow] if workflow else [w["workflowId"] for w in document.get("workflows", [])]
        for workflow_id in ids:
            run = run_profile(url, workflow_id, inputs=inputs, servers=servers)
            results.append({"model": entry["model"], "profile": url, "digest": entry["descriptor"].get("digest"), **run})
    return results
