"""The Hermes adapter's per-provider capture check, against the patched examples: an exhausted
account window is a quota wall until its reset, a credentials_required route must not be pinned
credentialless, and provider/base_url/model are never spliced across captures."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location(
    "hermes_oracle", ROOT / "integrations/hermes/client/models-metadata/oracle.py")
oracle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(oracle)
GRAMMAR = oracle.Grammar.load(str(ROOT / "integrations/hermes/client/models-metadata/grammar.v0.paths.tsv"))


def _facts(name):
    return json.loads((ROOT / "examples/facts" / name).read_text())


def _messages(findings):
    return " | ".join(f["message"] for f in findings)


def test_patched_examples_are_in_grammar():
    for name in ("openai.gpt-6.1-sol.codex.json", "openrouter.claude-sonnet-5.5.json"):
        assert GRAMMAR.check(_facts(name)) == [], name


def test_exhausted_account_window_is_a_quota_wall_until_its_reset():
    facts = _facts("openai.gpt-6.1-sol.codex.json")
    route = {"provider": "openai", "model": "gpt-6.1-sol", "credentials_present": True}
    findings = GRAMMAR.check_capture(facts, route)
    assert "quota wall" in _messages(findings)
    assert "scope account" in _messages(findings)
    # After the reset the same capture reports no wall.
    assert GRAMMAR.check_capture(facts, route, now="2026-12-06T00:00:00Z") == []


def test_spliced_route_leg_is_a_finding():
    facts = _facts("openai.gpt-6.1-sol.codex.json")
    route = {"provider": "openrouter", "model": "gpt-6.1-sol", "credentials_present": True}
    findings = GRAMMAR.check_capture(facts, route, now="2026-12-06T00:00:00Z")
    assert "never spliced" in _messages(findings)


def test_credentials_required_route_must_not_be_pinned_credentialless():
    facts = _facts("openrouter.claude-sonnet-5.5.json")
    route = {"provider": "openrouter", "model": "anthropic/claude-sonnet-5.5", "credentials_present": False}
    findings = GRAMMAR.check_capture(facts, route)
    assert "do not pin it" in _messages(findings)
    route["credentials_present"] = True
    assert GRAMMAR.check_capture(facts, route) == []
