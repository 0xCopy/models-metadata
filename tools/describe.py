"""Rewrite the describedby descriptors in examples/listing.json from the files they point at.

A descriptor's digest is the revision of the document it describes, so it must be
regenerated whenever that document changes. tests/test_profile.py checks they match.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://0xcopy.github.io/models-metadata/"


def local(url: str) -> Path:
    assert url.startswith(SITE), url
    return ROOT / url[len(SITE):]


def refresh(descriptor: dict) -> dict:
    data = local(descriptor["urls"][0]).read_bytes()
    return {**descriptor, "digest": "sha256:" + hashlib.sha256(data).hexdigest(), "size": len(data)}


def main() -> None:
    path = ROOT / "examples" / "listing.json"
    listing = json.loads(path.read_text(encoding="utf-8"))
    for item in listing["data"]:
        if "describedby" in item:
            item["describedby"] = [refresh(d) for d in item["describedby"]]
    path.write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
