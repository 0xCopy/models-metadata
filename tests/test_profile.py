"""Checks for the schemas, the examples and the Arazzo documents.

Run: python -m pytest tests  (needs jsonschema and pytest; jq for the merge test).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://0xcopy.github.io/models-metadata/"
VENDOR = ROOT / "tests" / "vendor"
LAYERS = ("model", "provider", "account")


def load(path: Path):
    # A facts or benchmarks document may be JSON or YAML (spec/profile.md, "Encoding").
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)


def documents(folder: Path):
    return sorted(p for p in folder.iterdir() if p.suffix in {".json", ".yaml", ".yml"})


SCHEMAS = {p.name: load(p) for p in (ROOT / "schemas").glob("*.json")}
REGISTRY = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in SCHEMAS.values())
ARAZZO_SCHEMA = load(VENDOR / "arazzo-1.1-schema-2026-04-15.json")
OPERATIONS = load(VENDOR / "operations.json")
FACTS_HOST = load(ROOT / "openapi" / "facts-host.v0.json")
ARAZZO_DOCS = sorted((ROOT / "arazzo").glob("*/arazzo.json"))
FACTS_DOCS = documents(ROOT / "examples" / "facts")
BENCH_DOCS = documents(ROOT / "examples" / "benchmarks")


def validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(SCHEMAS[name], registry=REGISTRY)


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_schemas_are_valid_2020_12(name):
    Draft202012Validator.check_schema(SCHEMAS[name])
    assert SCHEMAS[name]["$id"] == SITE + "schemas/" + name


@pytest.mark.parametrize("path", FACTS_DOCS, ids=lambda p: p.name)
def test_facts_examples_validate(path):
    errors = sorted(validator("facts.v0.json").iter_errors(load(path)), key=str)
    assert not errors, [e.message for e in errors]


@pytest.mark.parametrize("path", BENCH_DOCS, ids=lambda p: p.name)
def test_benchmark_examples_validate(path):
    doc = load(path)
    errors = sorted(validator("benchmarks.v0.json").iter_errors(doc), key=str)
    assert not errors, [e.message for e in errors]
    for result in doc["results"]:
        for point in result.get("points", []):
            assert result["x"] in point and result["y"] in point


def test_every_member_is_optional():
    for name in ("facts.v0.json", "benchmarks.v0.json"):
        assert validator(name).is_valid({})
    assert validator("listing.v0.json").is_valid({"id": "m", "object": "model"})


def test_listing_descriptors_match_the_documents_they_name():
    listing = load(ROOT / "examples" / "listing.json")
    v = validator("listing.v0.json")
    for item in listing["data"]:
        assert v.is_valid(item)
        for d in item.get("describedby", []):
            data = (ROOT / d["urls"][0][len(SITE):]).read_bytes()
            assert d["digest"] == "sha256:" + hashlib.sha256(data).hexdigest(), "run scripts/describe.py"
            assert d["size"] == len(data)


@pytest.mark.parametrize("path", ARAZZO_DOCS, ids=lambda p: p.parent.name)
def test_arazzo_documents_validate_against_arazzo_1_1(path):
    doc = load(path)
    errors = sorted(Draft202012Validator(ARAZZO_SCHEMA).iter_errors(doc), key=str)
    assert not errors, [e.message for e in errors]
    assert doc["arazzo"].startswith("1.1.")
    assert doc["$self"] == SITE + path.relative_to(ROOT).as_posix()


def _operation_ids(source: dict, doc_path: Path) -> set[str]:
    url = source["url"]
    if url.startswith("http"):
        known = {s["url"]: set(s["operationIds"]) for s in OPERATIONS.values()}
        assert url in known, f"pin {url} in tests/vendor/operations.json"
        return known[url]
    target = (doc_path.parent / url).resolve()
    assert target == (ROOT / "openapi" / "facts-host.v0.json").resolve()
    return {op["operationId"] for item in FACTS_HOST["paths"].values() for op in item.values()}


@pytest.mark.parametrize("path", ARAZZO_DOCS, ids=lambda p: p.parent.name)
def test_every_step_names_a_real_operation_and_document(path):
    doc = load(path)
    sources = {s["name"]: _operation_ids(s, path) for s in doc["sourceDescriptions"]}
    for wf in doc["workflows"]:
        for step in wf["steps"]:
            m = re.fullmatch(r"\$sourceDescriptions\.([A-Za-z0-9_-]+)\.(.+)", step["operationId"])
            assert m, step["operationId"]
            assert m.group(2) in sources[m.group(1)], step["operationId"]
            for p in step.get("parameters", []):
                if p["name"] == "document":
                    assert (ROOT / "examples" / "facts" / p["value"]).is_file(), p["value"]


def _schema_has_path(dotted: str) -> bool:
    """Workflow output names are <layer>[.<section>[.<field>]] in the facts schema."""
    layer, *rest = dotted.split(".")
    if layer not in LAYERS:
        return False
    node = SCHEMAS["facts.v0.json"]
    for key in rest:
        if key.startswith("x-"):
            return True
        node = node.get("anyOf", [node])[0]
        props = node.get("properties", {})
        if key in props:
            node = props[key]
        elif isinstance(node.get("additionalProperties"), dict):
            node = node["additionalProperties"]
        else:
            return False
    return True


@pytest.mark.parametrize("path", ARAZZO_DOCS, ids=lambda p: p.parent.name)
def test_workflow_outputs_name_facts_paths(path):
    for wf in load(path)["workflows"]:
        for name in wf["outputs"]:
            assert _schema_has_path(name), f"{wf['workflowId']}: {name}"


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq not installed")
def test_layers_merge_with_jq_star():
    docs = {p.stem: load(p) for p in FACTS_DOCS}
    model = docs["openai.gpt-6.1-sol.model"]
    api = docs["openai.gpt-6.1-sol.api"]
    plan = docs["openai.gpt-6.1-sol.chatgpt-plan"]
    codex = docs["openai.gpt-6.1-sol.codex"]
    profile = {"model": model, "provider": api, "account": plan}
    run = lambda expr, data: json.loads(subprocess.run(["jq", "-c", expr], input=json.dumps(data),
                                                     capture_output=True, text=True, check=True).stdout)
    effective = "(.model * .provider * .account)"
    # The metered API route: model facts plus the API's prices.
    assert run(f"{{model, provider}} | (.model * .provider).pricing.tokens.cache_write.PT12H", profile) == 5
    # On the ChatGPT plan, null replaces the token prices and previous_response_id is unsupported.
    assert run(f"{effective}.pricing.tokens", profile) is None
    assert run(f"{effective}.controls.previous_response_id.support", profile) == "unsupported"
    # Codex narrows the served context; the model's own limit is still visible in its layer.
    profile["account"] = run(".[0] * .[1]", [plan, codex])
    assert run(f"{effective}.limit.context", profile) == 500000
    assert run(".model.limit.context", profile) == 1050000


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq not installed")
def test_tier_multiplier_and_account_limits_read_with_jq():
    docs = {p.stem: load(p) for p in FACTS_DOCS}
    run = lambda expr, data: json.loads(subprocess.run(["jq", "-c", expr], input=json.dumps(data),
                                                     capture_output=True, text=True, check=True).stdout)
    api = docs["openai.gpt-6.1-sol.api"]
    # Flex input price per million: the rate times the tier's multiplier, no unit conversion.
    assert run(".pricing.tokens.input * .service_tiers.price_multiplier.flex", api) == 1
    profile = {"provider": docs["anthropic.claude-sonnet-5.5.api"], "account": docs["anthropic.claude-sonnet-5.5.start-tier"]}
    effective = run("(.provider * .account).rate_limits", profile)
    assert effective["input_tokens_per_minute"] == 2000000 and effective["counts_cache_reads"] is False
    assert run(".provider.replay.fields.thinking", profile) == "required"


def test_every_new_section_is_exercised_or_declared_schema_only():
    """A section with no example must be listed here, so an untested field is a visible decision."""
    schema_only = {"template", "balance", "lifecycle", "function_calling", "streaming", "modes", "embeddings"}
    used = {key for p in FACTS_DOCS for key in load(p)} - {"$schema", "layer", "as_of", "scope"}
    workflow_outputs = {name.split(".")[1] for p in ARAZZO_DOCS for wf in load(p)["workflows"]
                        for name in wf["outputs"] if "." in name}
    sections = set(SCHEMAS["facts.v0.json"]["properties"]) - {"$schema", "layer", "as_of", "scope"}
    assert sections - used - workflow_outputs <= schema_only, sections - used - workflow_outputs - schema_only


def test_same_model_three_routes_three_prices():
    docs = {p.stem: load(p) for p in FACTS_DOCS}
    per_million = {}
    for name in ("anthropic.claude-sonnet-5.5.api", "openrouter.claude-sonnet-5.5", "nous.claude-sonnet-5.5"):
        t = docs[name]["pricing"]["tokens"]
        per_million[name] = round(t["input"] * 1_000_000 / t["per"], 6)
    assert per_million == {"anthropic.claude-sonnet-5.5.api": 2, "openrouter.claude-sonnet-5.5": 2,
                           "nous.claude-sonnet-5.5": 1.6}
    assert "PT1H" not in docs["nous.claude-sonnet-5.5"]["pricing"]["tokens"]["cache_write"]


def test_profile_does_not_name_one_agent_harness():
    """Keep the profile neutral; named adapters and their tests are not the profile."""
    word = "her" + "mes"
    adapter = f"integrations/{word}/"
    adapter_tests = (f"tests/test_{word}_",)
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    for name in filter(None, tracked.split("\0")):
        # The adapter, its tests, the integrations inventory and the survey
        # (which by design names every reader) are not the profile.
        if name.startswith(adapter) or name.startswith(adapter_tests) or name == "integrations/VENDORS.md" \
                or name.startswith("survey/"):
            continue
        path = ROOT / name
        if path.is_file() and path.suffix in {".json", ".md", ".py", ".yml", ".mjs", ".toml"}:
            assert word not in path.read_text(encoding="utf-8").lower(), path


def test_effective_profiles_are_current():
    """examples/effective/ is generated by scripts/resolve.py from the workflows and facts."""
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "resolve.py"), "--check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_effective_profiles_merge_layers_least_specific_first():
    codex = load(ROOT / "examples" / "effective" / "openai.codex_on_chatgpt_plan.json")
    assert codex["layers"]["model"]["limit"]["context"] == 1050000
    assert codex["effective"]["limit"]["context"] == 500000
    assert load(ROOT / "examples" / "effective" / "ollama.profile.json")["live"], "an all-live workflow lists what a runner must fill"
