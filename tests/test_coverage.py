"""Checks for coverage/: every gap names a facts path, and every named path exists in the schema."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS = json.loads((ROOT / "schemas" / "facts.v0.json").read_text(encoding="utf-8"))
HARNESSES = json.loads((ROOT / "coverage" / "harnesses.json").read_text(encoding="utf-8"))
LITELLM = json.loads((ROOT / "coverage" / "litellm-keys.json").read_text(encoding="utf-8"))
SECTIONS = FACTS["properties"]
PATH = re.compile(r"(?<![.\w])(" + "|".join(sorted(SECTIONS, key=len, reverse=True)) + r")\.([a-z_]+)")


def members(section: str) -> set[str]:
    node = SECTIONS[section]
    node = node["anyOf"][0] if "anyOf" in node else node
    props = set(node.get("properties", {}))
    if isinstance(node.get("additionalProperties"), dict):
        props.add("*")
    return props


def named_paths(text: str):
    for section, member in PATH.findall(text or ""):
        yield section, member


def test_every_gap_names_where_it_goes():
    for harness in HARNESSES["harnesses"]:
        for row in harness["fields"]:
            if row["status"] in ("partial", "missing"):
                assert row.get("facts"), (harness["name"], row["field"])


def test_every_litellm_key_is_mapped():
    assert len(LITELLM["keys"]) >= 285
    for key, entry in LITELLM["keys"].items():
        assert entry["facts"], key


def test_named_paths_exist_in_the_schema():
    texts = [row.get("facts") or "" for h in HARNESSES["harnesses"] for row in h["fields"] if row["status"] != "client_policy"]
    texts += [entry["facts"] for entry in LITELLM["keys"].values()]
    unknown = set()
    for text in texts:
        for section, member in named_paths(text):
            have = members(section)
            if member not in have and "*" not in have:
                unknown.add(f"{section}.{member}")
    # Request field names under controls and tool names under tools are open maps.
    assert not unknown, sorted(unknown)
