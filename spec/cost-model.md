# Cost model v0: what a request costs, and what keeping a cache costs

Status: proposal, version 0. Normative for the members it names; it adds no section to the facts schema, only optional members inside `caching`, `pricing` and `batch`.

A facts document says what a route charges. This page says how to turn those facts into the price of one request, and into the price of holding a cached prefix over time (a lease). It is vendor-neutral: every term below is a facts path, and each vendor maps onto the same paths. [scripts/cost.py](../scripts/cost.py) implements it, and [tests/test_cost.py](../tests/test_cost.py) checks it against the vendors' own worked numbers.

## Counts

A request is priced from normalized counts:

| Count | Meaning |
| --- | --- |
| `input` | Prompt tokens that were neither read from nor written to a cache. |
| `cache_read` | Prompt tokens read from a cache entry. |
| `cache_write.<lifetime>` | Prompt tokens written to a cache entry, keyed by lifetime as in `pricing.tokens.cache_write`, or `unspecified`. |
| `output`, `reasoning` | Generated tokens, where the route prices reasoning apart. |

A response's own counters reach this shape through `caching.usage`: `read` and `write` point at the totals, `write_by_ttl` at the write total split by lifetime, `input` at the input counter, and `input_is` says what that counter holds. With `uncached_remainder` the prompt is `input + cache_read + Σ cache_write`; with `total` the uncached part is `input - cache_read - Σ cache_write`. When `input_is` is absent the uncached input is unknown, and a consumer must not guess it.

## Rates for one request

The effective rate of each count is found in this order:

1. **Prompt length.** `L` is the sum of the counts an override's `prompt_counts` names. An override that compares against an input size but has no `prompt_counts` leaves the length undefined by its source; a consumer that prices it anyway reports the choice it made.
2. **Overrides.** Start from `pricing.tokens`. Apply each entry of `tokens.overrides` whose conditions all hold (`above_input_tokens` is `L >` the value, `up_to_input_tokens` is `L <=`, the rest are equality), in order, later fields winning. An override replaces rates for the whole request, not for the tokens past the threshold. An override that sets `input` but not a cache rate drops the base cache rate: it follows the new input through `relative`, or becomes unknown.
3. **Relative rates.** Where a cache rate is absent and `tokens.relative` (or the override's own `relative`) gives a multiplier, the rate is `input × multiplier`. An absolute rate wins, and where both are given they must agree.
4. **Multipliers.** Multiply every rate, cache rates included, by the service tier's `service_tiers.price_multiplier`, by `batch.price_multiplier` for a batch request, and by `pricing.regional.multipliers[value]` (or `pricing.regional_multiplier`) where inference is pinned to a region. These commute. A mode listed in `batch.excludes_modes` cannot be combined with batch.
5. **Unknown is not zero.** A count above zero whose rate is still absent makes the total unknown.

The cost of the request is then

    cost = ( input·r_input + output·r_output + reasoning·r_reasoning
           + cache_read·r_read + Σ_T cache_write_T·r_write,T ) / tokens.per

## The lease

A cache entry is a lease on a prefix. `caching.<implicit|explicit>` describes its terms:

| Term | Member |
| --- | --- |
| How it is requested | `placement`: `block` (a marker on a content block ends a cached prefix, a breakpoint), `request` (one request-level field caches the longest reusable prefix); `param`, `targets`, `max_breakpoints` or `max_writes` |
| How long it lasts | `ttl` (the lifetimes offered), `default_ttl`, `ttl_param`, `ttl_is` (`sliding`, `minimum`, `best_effort`) |
| When the clock starts | `ttl_from`: `request_start` or `response_end` |
| Whether a read renews it | `refresh_on_hit`; a renewal is priced as a read |
| When it can be read | `readable_after`: `response_start` or `response_end` |
| How far a read looks back | `lookback` positions before a breakpoint; `lookback_collapses` names block types whose consecutive runs count as one position |
| Mixed lifetimes | `ttl_order: longest_first`: every longer-lived breakpoint comes before every shorter-lived one |
| Who shares it | `scope` (`organization`, `workspace`, `project`, `api_key`, `key_param`); `partitions` lists request fields whose values keep separate caches |
| Smallest prefix | `min_tokens` |

A read happens only when the prefix matches an entry in the same scope and partitions, still within its lifetime, within `lookback` of the breakpoint, and at least `min_tokens` long. Anything else is a write or uncached input.

## Planning a lease

With rates relative to input (`r = r_read / r_input`, `w_T = r_write,T / r_input`), caching a prefix for lifetime `T` costs less than sending it uncached once it has been read

    n*(T) = ceil( (w_T − 1) / (1 − r) )

times. `ρ_T = w_T / r` is how many reads one write costs. For a prefix of `P` tokens re-read at gaps `g₁ … g_k` with a `sliding` lifetime, tier `T` writes `1 + #{gᵢ > T}` times and reads the rest, so its cost is `P · r_input · (w_T · writes + r · reads) / per`. The cheapest tier is the one that minimizes that sum; a longer tier pays more per write and wins only when enough gaps fall between the two lifetimes.

## How vendors map

The examples in [examples/facts/](../examples/facts/) are the reference mapping.

| Route | Lease | Prices | Gaps the sources leave |
| --- | --- | --- | --- |
| Anthropic Messages API (`anthropic.claude-*.api`) | Explicit only; `block` and `request` placement; 5m and 1h, sliding from request start, renewed by reads; 4 breakpoints; 20-position lookback with tool runs collapsed; longest lifetime first; readable from the first streamed byte; per workspace on the Claude API. Fast and standard speeds keep separate caches (`partitions: ["/speed"]`). | Absolute rates plus `relative` (5m write 1.25x, 1h write 2x, read 0.05x on Opus 5.5 and Sonnet 5.5, 0.1x on Haiku 5.5); batch 0.5; `inference_geo: "us"` 1.1x on every category; fast mode as a `mode` override; Haiku 5.5's whole-prompt override above 100,000 tokens counts reads and writes. | Lookback and workspace scope are documented for the Claude API; Bedrock and Google-managed Google Cloud keep caches per organization and price regions themselves. |
| OpenAI Responses API (`openai.gpt-6.1-sol.api`) | Implicit and explicit; 30m and 12h; `minimum`; up to 4 writes. | Absolute rates; override above 272,000 input; service tiers flex 0.5, fast 2, ultrafast 6; batch 0.5 on a separate endpoint; regional 1.1. | The pinned sources do not state `input_is` or the override's `prompt_counts`. |
| OpenRouter (`openrouter.claude-sonnet-5.5`) | Not described: no `caching` section. | Per-token rates with 5m and 1h writes; `routing.upstream_field` names the upstream that served the request. | The lease is the upstream's; a consumer reads it from the upstream's own route. |
| Nous Portal (`nous.claude-sonnet-5.5`) | Not described. | Charged rates 20% under list; a 5m write only. | A 1h write has no rate, so a request that makes one has an unknown cost. |
| Rented GPU (`gpu-rental.illustrative`) | No token cache price: a cached prefix costs the memory and time it holds. | `pricing.time` and `pricing.transfer`. | Outside the token formula; priced per hour. |

## Mapping a twin

A twin is a facts document for one route that follows the vendor's own documentation member for member, so a consumer can price that route without vendor code. The Claude twin maps Anthropic's terms this way:

| Anthropic term | Facts path |
| --- | --- |
| `cache_control` on a block; top-level `cache_control` | `caching.explicit.param`, `placement: ["block", "request"]` |
| `ttl: "5m" \| "1h"` | `caching.explicit.ttl`, `ttl_param`, `default_ttl` |
| Up to 4 breakpoints; 20-block lookback | `max_breakpoints`, `lookback`, `lookback_collapses` |
| `usage.cache_read_input_tokens` | `caching.usage.read` |
| `usage.cache_creation_input_tokens` and `usage.cache_creation.ephemeral_{5m,1h}_input_tokens` | `caching.usage.write`, `write_by_ttl` |
| `usage.input_tokens` (after the last breakpoint) | `caching.usage.input`, `input_is: "uncached_remainder"` |
| 5m write 1.25x, 1h write 2x, hit 0.05x / 0.1x | `pricing.tokens.relative` |
| Batch 50% | `batch.price_multiplier` |
| `inference_geo: "us"` 1.1x | `pricing.regional` |
| `speed: "fast"` | `modes.fast.body`, an override with `mode: "fast"`, `batch.excludes_modes`, `caching.explicit.partitions` |
| Haiku 5.5 over 100,000 prompt tokens | `tokens.overrides[].above_input_tokens`, `prompt_counts` |

Sources: [pricing](https://platform.claude.com/docs/en/about-claude/pricing), [prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) and [fast mode](https://platform.claude.com/docs/en/build-with-claude/fast-mode), read 2026-12-04.
