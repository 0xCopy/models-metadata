"""Resolve every workflow statically into examples/effective/, one file per workflow.

Static means no network and no runner: a step that reads a facts document from the facts
host is answered from the file in examples/facts/, and its outputs are evaluated against it
(``$response.body`` or ``$response.body#/json/pointer``). A workflow output that needs any
other step (a live call to the provider's API) is listed under ``live`` instead.

Each result holds the three layers as the workflow returns them and their merge, least
specific first, with jq's ``*`` semantics (objects merge recursively, anything else on the
right replaces). A consumer that reads only static data reads ``effective``; a runner that
executes the live steps fills the outputs named in ``live``.

    python scripts/resolve.py          # rewrite examples/effective/
    python scripts/resolve.py --check  # exit 1 when examples/effective/ is out of date
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "effective"
LAYERS = ("model", "provider", "account")
FACTS_OPERATION = "getFacts"
STEP_OUTPUT = re.compile(r"^\$steps\.([A-Za-z0-9_-]+)\.outputs\.([A-Za-z0-9_.-]+)$")


def merge(a, b):
    """jq's ``a * b``."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = copy.deepcopy(a)
        for key, val in b.items():
            out[key] = merge(out[key], val) if key in out else copy.deepcopy(val)
        return out
    return copy.deepcopy(b)


def pointer(doc, ptr: str):
    for token in ptr.lstrip("/").split("/") if ptr else ():
        token = token.replace("~1", "/").replace("~0", "~")
        doc = doc[int(token)] if isinstance(doc, list) else doc[token]
    return doc


def set_path(doc: dict, dotted: list[str], value) -> None:
    for key in dotted[:-1]:
        doc = doc.setdefault(key, {})
    doc[dotted[-1]] = value


def static_steps(workflow: dict, facts_source: str) -> dict[str, dict]:
    """stepId -> outputs, for every step that reads a facts document."""
    resolved = {}
    for step in workflow["steps"]:
        if step.get("operationId") != f"$sourceDescriptions.{facts_source}.{FACTS_OPERATION}":
            continue
        name = next(p["value"] for p in step["parameters"] if p["name"] == "document")
        body = json.loads((ROOT / "examples" / "facts" / name).read_text(encoding="utf-8"))
        outputs = {}
        for key, expr in step.get("outputs", {}).items():
            if expr == "$response.body":
                outputs[key] = body
            elif isinstance(expr, str) and expr.startswith("$response.body#"):
                outputs[key] = pointer(body, expr[len("$response.body#"):])
        resolved[step["stepId"]] = outputs
    return resolved


def resolve(arazzo_path: Path) -> dict[str, dict]:
    doc = json.loads(arazzo_path.read_text(encoding="utf-8"))
    facts_source = next((s["name"] for s in doc["sourceDescriptions"] if s["url"].endswith("facts-host.v0.json")), None)
    results = {}
    for workflow in doc["workflows"]:
        steps = static_steps(workflow, facts_source) if facts_source else {}
        layers: dict[str, dict] = {}
        live = []
        for name, expr in workflow.get("outputs", {}).items():
            match = STEP_OUTPUT.match(expr) if isinstance(expr, str) else None
            if not match or match.group(1) not in steps or match.group(2) not in steps[match.group(1)]:
                live.append(name)
                continue
            value = copy.deepcopy(steps[match.group(1)][match.group(2)])
            path = name.split(".")
            if path[0] not in LAYERS:
                live.append(name)
                continue
            if len(path) == 1:
                layers[path[0]] = merge(layers.get(path[0], {}), value)
            else:
                set_path(layers.setdefault(path[0], {}), path[1:], value)
        effective: dict = {}
        for layer in LAYERS:
            if layer in layers:
                effective = merge(effective, layers[layer])
        rel = arazzo_path.relative_to(ROOT).as_posix()
        results[f"{arazzo_path.parent.name}.{workflow['workflowId']}.json"] = {
            "workflow": f"{rel}#{workflow['workflowId']}",
            "layers": {k: layers[k] for k in LAYERS if k in layers},
            "effective": effective,
            "live": sorted(live),
        }
    return results


def render() -> dict[str, str]:
    files = {}
    for path in sorted((ROOT / "arazzo").glob("*/arazzo.json")):
        for name, result in resolve(path).items():
            files[name] = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    return files


def main(argv: list[str]) -> int:
    files = render()
    if "--check" in argv:
        current = {p.name: p.read_text(encoding="utf-8") for p in OUT.glob("*.json")} if OUT.is_dir() else {}
        if current != files:
            print("examples/effective/ is out of date: run python scripts/resolve.py", file=sys.stderr)
            return 1
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in set(p.name for p in OUT.glob("*.json")) - set(files):
        (OUT / stale).unlink()
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
