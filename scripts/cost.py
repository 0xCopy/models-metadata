"""Price one request from a facts document, as spec/cost-model.md defines it.

    python scripts/cost.py examples/facts/anthropic.claude-opus-5.5.api.json \\
        '{"input": 10000, "cache_read": 40000, "output": 15000}'

Counts are normalized: ``input`` is the uncached remainder, ``cache_write`` is keyed by
lifetime. ``normalize`` turns a raw response ``usage`` object into that shape using the
document's ``caching.usage`` pointers. A count with no rate makes the total unknown (None),
never zero.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

RATES = ("input", "output", "reasoning", "cache_read")


def _get(doc, ptr: str):
    for token in ptr.lstrip("/").split("/"):
        if not isinstance(doc, dict) or token not in doc:
            return None
        doc = doc[token]
    return doc


def normalize(response: dict, usage: dict) -> dict:
    """Raw response -> {input, output, cache_read, cache_write: {ttl: n}} per caching.usage."""
    read = _get(response, usage["read"]) or 0 if "read" in usage else 0
    by_ttl = {ttl: _get(response, p) or 0 for ttl, p in usage.get("write_by_ttl", {}).items()}
    total_write = _get(response, usage["write"]) or 0 if "write" in usage else sum(by_ttl.values())
    if not by_ttl and total_write:
        by_ttl = {"unspecified": total_write}
    raw_input = _get(response, usage.get("input", "/usage/input_tokens")) or 0
    if usage.get("input_is") == "total":
        raw_input -= read + total_write
    elif usage.get("input_is") is None and raw_input:
        raise ValueError("caching.usage.input_is is not stated; the uncached input is unknown")
    out = _get(response, "/usage/output_tokens") or 0
    return {"input": raw_input, "output": out, "cache_read": read, "cache_write": by_ttl}


def _derive(rates: dict) -> dict:
    """Fill cache rates the source gives only as multipliers of input. Absolute wins."""
    rel = rates.get("relative", {})
    if "cache_read" not in rates and "cache_read" in rel:
        rates["cache_read"] = rates["input"] * rel["cache_read"]
    writes = dict(rates.get("cache_write", {}))
    for ttl, m in rel.get("cache_write", {}).items():
        writes.setdefault(ttl, rates["input"] * m)
    if writes:
        rates["cache_write"] = writes
    return rates


def rates_for(facts: dict, counts: dict, *, mode=None, service_tier=None, batch=False, region=None):
    """Effective per-token rates for one request, with the assumptions made on the way."""
    pricing = facts["pricing"]
    tokens = pricing["tokens"]
    assumed = []
    if batch and mode and mode in (facts.get("batch") or {}).get("excludes_modes", []):
        raise ValueError(f"mode {mode!r} is not available with batch")
    # 1. Base rates, then every override whose conditions hold, in order; later fields win.
    rates = {k: tokens[k] for k in (*RATES, "cache_write", "relative") if k in tokens}
    for o in tokens.get("overrides", []):
        if "above_input_tokens" in o or "up_to_input_tokens" in o:
            counted = o.get("prompt_counts")
            if counted is None:
                counted = ["input", "cache_read", "cache_write"]
                assumed.append("prompt length counts input, cache reads and writes (source does not say)")
            length = sum(sum(counts.get(c, {}).values()) if c == "cache_write" else counts.get(c, 0)
                         for c in counted)
            if "above_input_tokens" in o and not length > o["above_input_tokens"]:
                continue
            if "up_to_input_tokens" in o and not length <= o["up_to_input_tokens"]:
                continue
        conds = {"mode": mode, "service_tier": service_tier, "batch": batch, "region": region}
        if any(k in o and o[k] != v for k, v in conds.items()):
            continue
        if any(k in o for k in ("thinking", "utc_hours", "utc_days")):
            assumed.append("skipped an override whose conditions this calculator does not evaluate")
            continue
        for k in (*RATES, "relative"):
            if k in o:
                rates[k] = o[k]
        if "cache_write" in o:
            rates["cache_write"] = o["cache_write"]
        if "input" in o:
            # Cache rates the override leaves out follow the new input through relative, or
            # become unknown; the base rates no longer apply.
            if "cache_read" not in o:
                rates.pop("cache_read", None)
            if "cache_write" not in o:
                rates.pop("cache_write", None)
    _derive(rates)
    # 2. Multipliers, which commute: tier, batch, region.
    m = 1.0
    if service_tier:
        m *= (facts.get("service_tiers") or {}).get("price_multiplier", {}).get(service_tier, 1)
    if batch:
        b = facts.get("batch") or {}
        if not b.get("available"):
            raise ValueError("batch is not available on this route")
        m *= b.get("price_multiplier", 1)
    if region:
        regional = pricing.get("regional")
        if regional:
            m *= regional.get("multipliers", {}).get(region, 1)
        elif "regional_multiplier" in pricing:
            m *= pricing["regional_multiplier"]
    for k in RATES:
        if k in rates:
            rates[k] *= m
    if "cache_write" in rates:
        rates["cache_write"] = {t: r * m for t, r in rates["cache_write"].items()}
    rates.pop("relative", None)
    return rates, assumed


def cost(facts: dict, counts: dict, **conditions) -> dict:
    """{'total': float | None, 'lines': {...}, 'missing': [...], 'assumed': [...]}."""
    per = facts["pricing"]["tokens"].get("per", 1)
    rates, assumed = rates_for(facts, counts, **conditions)
    lines, missing = {}, []
    for k in RATES:
        n = counts.get(k, 0)
        if n:
            if k in rates:
                lines[k] = n * rates[k] / per
            else:
                missing.append(k)
    for ttl, n in counts.get("cache_write", {}).items():
        if n:
            r = rates.get("cache_write", {}).get(ttl)
            if r is None:
                missing.append(f"cache_write.{ttl}")
            else:
                lines[f"cache_write.{ttl}"] = n * r / per
    total = None if missing else round(sum(lines.values()), 10)
    return {"total": total, "lines": lines, "missing": missing, "assumed": assumed}


def payback_reads(facts: dict, ttl: str, **conditions) -> int | None:
    """Reads after which caching a prefix for ttl costs less than sending it uncached."""
    rates, _ = rates_for(facts, {}, **conditions)
    i, r, w = rates.get("input"), rates.get("cache_read"), rates.get("cache_write", {}).get(ttl)
    if None in (i, r, w) or r >= i:
        return None
    return max(1, math.ceil((w / i - 1) / (1 - r / i) - 1e-12))


if __name__ == "__main__":
    facts = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(cost(facts, json.loads(sys.argv[2])), indent=2))
