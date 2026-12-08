"""The cost model in spec/cost-model.md, checked against vendors' own worked numbers."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cost  # noqa: E402

FACTS = {p.stem: json.loads(p.read_text()) for p in (ROOT / "examples" / "facts").glob("*.json")}
SONNET, HAIKU, OPUS = (FACTS[f"anthropic.claude-{m}.api"] for m in ("sonnet-5.5", "haiku-5.5", "opus-5.5"))


def test_anthropic_worked_example_opus_5_5():
    # platform.claude.com/docs/en/about-claude/pricing: 10,000 uncached input, 40,000 cache
    # reads and 15,000 output tokens on Opus 5.5 cost $0.348 in tokens.
    got = cost.cost(OPUS, {"input": 10000, "cache_read": 40000, "output": 15000})
    assert got["total"] == pytest.approx(0.348) and not got["assumed"]


def _absolute_and_relative(tokens):
    yield tokens
    yield from tokens.get("overrides", [])


@pytest.mark.parametrize("name", sorted(FACTS))
def test_relative_rates_agree_with_absolute_rates(name):
    tokens = (FACTS[name].get("pricing") or {}).get("tokens") or {}
    for t in _absolute_and_relative(tokens):
        rel = t.get("relative") or tokens.get("relative")
        if not rel or "input" not in t:
            continue
        if "cache_read" in t and "cache_read" in rel:
            assert t["cache_read"] == pytest.approx(t["input"] * rel["cache_read"])
        for ttl, m in rel.get("cache_write", {}).items():
            if ttl in t.get("cache_write", {}):
                assert t["cache_write"][ttl] == pytest.approx(t["input"] * m)


def test_whole_prompt_threshold_counts_cache_reads():
    # Haiku 5.5: 20,000 uncached + 90,000 read is a 110,000-token prompt, over 100,000,
    # so the whole request pays the higher prices even though most of it is a hit.
    over = cost.cost(HAIKU, {"input": 20000, "cache_read": 90000, "output": 1000})
    assert over["total"] == pytest.approx(20000 * 0.5e-6 + 90000 * 0.05e-6 + 1000 * 2.5e-6)
    under = cost.cost(HAIKU, {"input": 5000, "cache_read": 90000, "output": 1000})
    assert under["total"] == pytest.approx(5000 * 0.1e-6 + 90000 * 0.01e-6 + 1000 * 0.5e-6)


def test_modifiers_stack_and_caching_rides_on_top():
    # Fast mode, then US residency, with the caching multiplier on top of both.
    rates, _ = cost.rates_for(OPUS, {}, mode="fast", region="us")
    assert rates["cache_read"] == pytest.approx(4 * 2 * 0.05 * 1.1)
    assert rates["cache_write"]["PT1H"] == pytest.approx(4 * 2 * 2 * 1.1)
    # Batch halves every category, cache included.
    rates, _ = cost.rates_for(SONNET, {}, batch=True)
    assert (rates["input"], rates["cache_read"], rates["cache_write"]["PT5M"]) == pytest.approx((1, 0.05, 1.25))


def test_fast_mode_is_not_available_with_batch():
    with pytest.raises(ValueError):
        cost.rates_for(OPUS, {}, mode="fast", batch=True)


def test_a_missing_rate_is_unknown_not_free():
    nous = FACTS["nous.claude-sonnet-5.5"]
    got = cost.cost(nous, {"input": 1000, "cache_write": {"PT1H": 5000}})
    assert got["total"] is None and got["missing"] == ["cache_write.PT1H"]


@pytest.mark.parametrize("ttl, reads", [("PT5M", 1), ("PT1H", 2)])
def test_payback_matches_the_vendor(ttl, reads):
    # prompt-caching docs: a 5-minute write pays off after one read, a 1-hour write after two.
    assert cost.payback_reads(SONNET, ttl) == reads


def test_usage_normalizes_by_ttl_and_input_semantics():
    response = {"usage": {"input_tokens": 50, "output_tokens": 7, "cache_read_input_tokens": 1000,
                          "cache_creation_input_tokens": 300,
                          "cache_creation": {"ephemeral_5m_input_tokens": 100, "ephemeral_1h_input_tokens": 200}}}
    counts = cost.normalize(response, SONNET["caching"]["usage"])
    assert counts == {"input": 50, "output": 7, "cache_read": 1000, "cache_write": {"PT5M": 100, "PT1H": 200}}
    by_ttl = SONNET["caching"]["usage"]["write_by_ttl"]
    assert sum(counts["cache_write"].values()) == 300 and set(by_ttl) == set(SONNET["pricing"]["tokens"]["cache_write"])


def test_an_override_the_source_leaves_unqualified_is_reported_as_assumed():
    api = FACTS["openai.gpt-6.1-sol.api"]
    got = cost.cost(api, {"input": 200000, "cache_read": 100000, "output": 10})
    assert got["assumed"] and got["total"] == pytest.approx(200000 * 4e-6 + 100000 * 0.2e-6 + 10 * 15e-6)
