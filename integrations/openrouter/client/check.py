#!/usr/bin/env python3
"""Reference client for the models-metadata contract (C1-C4), stdlib only.

Reads a /models listing, takes the first `describedby` descriptor whose mediaType is
application/json, decodes its inline `data`, verifies size and sha256 over the exact
bytes, then reports the facts' limit.context / limit.output. Any failure is a warning
on stderr and exit 0: without the integration the client behaves exactly as before (C5).

Usage: check.py <listing.json> [model-id]
"""
import base64
import hashlib
import json
import sys


def warn(msg):
    print(f"warning: {msg}", file=sys.stderr)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    try:
        with open(sys.argv[1], encoding="utf-8-sig") as handle:
            listing = json.loads(handle.read())
    except Exception as e:
        warn(f"listing is not readable JSON: {e}")
        return 0
    if not isinstance(listing, dict):
        warn("listing is not a JSON object; behaving as without the integration")
        return 0
    wanted = sys.argv[2] if len(sys.argv) > 2 else None
    items = listing.get("data") if isinstance(listing.get("data"), list) else []
    item = next((i for i in items if isinstance(i, dict) and (not wanted or i.get("id") == wanted)), None)
    if item is None:
        warn("model not in listing")
        return 0
    descriptors = item.get("describedby") if isinstance(item.get("describedby"), list) else []
    desc = next((d for d in descriptors
                 if isinstance(d, dict) and str(d.get("mediaType", "")).split(";")[0] in ("application/json", "application/yaml")), None)
    if desc is None:
        warn("no application/json describedby descriptor; behaving as without the integration")
        return 0
    if not isinstance(desc.get("data"), str) or not desc.get("data"):
        warn("descriptor is urls-only; fetch it with a short timeout and verify the same way (C2)")
        return 0
    try:
        raw = base64.b64decode(desc["data"], validate=True)
    except Exception as e:
        warn(f"bad base64 in describedby.data: {e}")
        return 0
    if len(raw) != desc.get("size"):
        warn(f"size mismatch: descriptor says {desc.get('size')}, bytes are {len(raw)}")
        return 0
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    if digest != desc.get("digest"):
        warn(f"digest mismatch: descriptor says {desc.get('digest')}, bytes hash to {digest}")
        return 0
    try:
        facts = json.loads(raw)
    except Exception as e:
        warn(f"facts bytes are not JSON: {e}")
        return 0
    if not isinstance(facts, dict):
        warn("facts payload is not a JSON object; behaving as without the integration")
        return 0
    out = {"model": item.get("id"), "layer": facts.get("layer")}
    limit = facts.get("limit") if isinstance(facts.get("limit"), dict) else {}
    for key in ("context", "output"):
        value = limit.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            out[key] = value
        elif value is not None:
            warn(f"limit.{key} is not a non-negative integer: {value!r} (ignored)")
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
