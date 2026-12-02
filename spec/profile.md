# Model profile v0: describing model routes with Arazzo

Status: proposal, version 0. Nothing here is deployed by any provider.

## Problem

A models listing (`GET /v1/models` and its relatives) says which model ids exist. It does not say how a route serves them, and no two vendors agree on the extra fields they add. An agent choosing a route needs facts that change with the model, the host and the account:

- the context and output limits as served, which an operator can set below the model's trained length;
- which request controls are honored, ignored or rejected (temperature is rejected by one vendor's current API version, ignored by another's newest models, and unsupported on a subscription route that the metered API accepts);
- cache modes, lifetimes, refresh on hit, minimum prefix and where the cache counters appear in a response;
- prices: per token with long-context overrides, per GPU-hour for rented hardware, per GB moved, per call, or a subscription;
- session features: stored state, compaction, background runs, resume;
- benchmark results, which are measured on a deployment and revised on their own schedule.

## Approach

The medium is an [Arazzo 1.1](https://spec.openapis.org/arazzo/v1.1.0.html) description. A route's profile is a workflow whose steps call operations the host already documents in OpenAPI, and whose outputs are the facts. Where a host's API publishes a fact, the step reads it from the live response. Where it does not, a step reads a static facts document. Either way the consumer runs one workflow and gets named outputs.

This repository defines three things, and borrows everything else:

| Piece | What it is |
| --- | --- |
| Output names | A workflow output is named `<layer>` or `<layer>.<section>[.<field>]`, where the path exists in [schemas/facts.v0.json](../schemas/facts.v0.json). |
| Facts document | [schemas/facts.v0.json](../schemas/facts.v0.json): the same sections, for facts no API serves. Hosted anywhere static; [openapi/facts-host.v0.json](../openapi/facts-host.v0.json) describes reading one so a workflow step can. |
| Benchmarks document | [schemas/benchmarks.v0.json](../schemas/benchmarks.v0.json): results for one subject, published and revised separately. |

Signalling uses one optional member on a listing item, `describedby`, an array of [OCI content descriptors](https://github.com/opencontainers/image-spec/blob/4feed4a6674e59d301b9294f187ac46acb2de99f/descriptor.md) ([schemas/listing.v0.json](../schemas/listing.v0.json)). The descriptor's `mediaType` says what the document is (`application/vnd.oai.workflows+json;version=1.1.0`, the type Arazzo registers), its `digest` is the revision, and `urls` locate it. A listing can describe a model without changing any native member.

## Layers

Every fact belongs to one of three layers, merged least specific first:

1. `model`: what the model's publisher says (trained context, modalities, reasoning levels).
2. `provider`: what the serving host says (served context, prices, cache behavior, template, deployment).
3. `account`: what a plan, client or tier changes (subscription billing, a client's context default, controls a plan does not accept).

The more specific layer wins. In particular the host, not the model card, decides the served context. A workflow returns each layer under its own name, so a consumer sees both the effective value and where it came from:

    (.model * .provider * .account).limit.context     # effective
    .model.limit.context                              # what the publisher says

jq's `*` is the merge: objects merge recursively, anything else from the right replaces. Absent means unknown at that layer. `null` means documented as not applying, and replaces the lower layer's value (a subscription route sets `pricing.tokens` to `null`). Arrays replace whole.

## Facts sections

Every member is optional and every section may carry `source` (URL), `basis` (`published`, `measured` or `assumed`) and `note`. Unknown members are refused except `x-` extensions.

| Section | Members |
| --- | --- |
| `scope` | `provider`, `model`, `openapi` and `operation` (the route), `api_version`, `plan`, `client`, `region` |
| `limit` | `context`, `input`, `output`, `trained_context` |
| `modalities` | `input`, `output` |
| `capabilities`, `tools` | names; tool name to `supported`, `ignored`, `rejected` or `unsupported` |
| `reasoning` | `param` (JSON Pointer into the request), `levels`, `default` |
| `controls` | per request field: `support`, `default`, `min`, `max`, `recommended` by task |
| `template` | `format`, `text`, `rendered_by`, `kwargs` |
| `caching` | `implicit` and `explicit`, each with `available`, `on_by_default`, `param`, `min_tokens`, `ttl`, `default_ttl`, `ttl_param`, `ttl_is` (`minimum`, `sliding`, `best_effort`), `refresh_on_hit`, `max_writes`; `usage` pointers to the read and write counters |
| `pricing` | `billing`, `currency`, and one object per kind of charge: `tokens` (`per`, rates, `cache_write` keyed by lifetime, `overrides` above an input size), `time` (`gpu_hour`, `gpu`, `gpus`, `market`, `increment`, `minimum`), `transfer` (`unit_bytes`, `ingress`, `egress`), `storage` (`gb_month`), `calls`, `units`, `recurring`, `x402` |
| `sessions` | `server_state`, `compaction`, `background`, `resume`, `steer`, `subagents`, `transports` |
| `deployment` | `engine`, `format`, `quantization`, `precision`, `profile`, `gpu`, `gpus` |
| `balance` | `credits_included`, `credits_purchased`, `allowance`, `period_until` |
| `lifecycle` | `deprecation`, `sunset`, `replacement` |

Rates are in the unit the source publishes. `tokens.per` says how many tokens one price buys (1 for a catalog priced per token, 1000000 for a price page per million), because Arazzo outputs select values and cannot convert them. A rented-GPU host fills `time`, `transfer` and `storage` and sets `tokens` to `null`.

## What OpenAPI already covers

The profile does not restate a route's request schema. Parameter types, ranges and defaults that the route's OpenAPI description declares stay there; `controls` records only what changes per model, version or plan, and ranges only for routes with no OpenAPI. Streaming event shapes belong in OpenAPI 3.2's `itemSchema`. An x402 payment over HTTP is a 402 response with a `PAYMENT-REQUIRED` header, which OpenAPI can declare; the facts document only says the route accepts it.

## Examples

| Workflow | Shows |
| --- | --- |
| [arazzo/ollama](../arazzo/ollama/arazzo.json) | Every value read live: `show` gives the model layer (trained context, thinking levels, template, quantization); loading with the operator's `num_ctx` and reading `ps` gives the served context; `balance` gives the account layer on Ollama's cloud. |
| [arazzo/openai](../arazzo/openai/arazzo.json) | The listing serves only id, owner, creation and shutdown date, so the shutdown date is read live and the rest comes from facts documents. One workflow for the metered API, one for Codex on a ChatGPT plan, where the account layer removes token prices, rejects stored state and narrows the context to 500,000. |
| [arazzo/claude-sonnet-5.5](../arazzo/claude-sonnet-5.5/arazzo.json) | One model on three provider layers (Anthropic, OpenRouter, Nous) with different prices, cache lifetimes and units. |

Benchmarks: [RULER for Llama 3.1 8B](../examples/benchmarks/ruler.llama-3.1-8b-instruct.json) (accuracy by context length, claimed 128K, effective 32K) and [needle-in-a-haystack for GPT-4 128K](../examples/benchmarks/niah.gpt-4-128k.json) (225 points by length and depth). [examples/listing.json](../examples/listing.json) shows a listing item pointing at a workflow.

## Prior art and what was borrowed

| Source | Decision |
| --- | --- |
| Arazzo 1.1 | The medium: workflows, outputs, selectors, success criteria, the registered media type. |
| OpenAPI 3.1 / 3.2 | Route descriptions the steps call; `operation` names an `operationId`. |
| OCI descriptor | `describedby` items, unchanged; digest grammar for revisions. |
| JSON Pointer (RFC 6901) | `param`, `usage` and output selectors. |
| ISO 8601 durations | Cache lifetimes and billing increments. |
| jq `*` | The layer merge, instead of a new merge algorithm. |
| vLLM `max_model_len`, NIM `NIM_MAX_MODEL_LEN`, Fireworks `trainingContextLength`, Ollama `num_ctx` | Served context separate from trained context. |
| OpenRouter pricing `overrides`, OpenAI long-context pricing | `tokens.overrides` above an input size. |
| NIM model profiles, Together deployment profiles | `deployment`, and benchmark subjects that name one. |
| RULER, needle-in-a-haystack, lm-evaluation-harness | Benchmark points as records with named axes. |
| Hugging Face model-index | Declined: per-model YAML in a card, not per route. |
| Bespoke `*_revision` members, claim wrappers per value | Declined in v0 drafts as redundant with descriptors and too heavy to query. |

## Open questions

- Arazzo states that runtime expressions are embedded with `{}` in condition strings and in string values generally; the Ollama workflow also embeds one in a selector. Runners may differ on that.
- A JSONPath selector yields a node list, so a filtered value arrives as a one-item list. Arazzo has no singular form.
- No AsyncAPI binding for stdio JSON-RPC was found, so app-server and stdio MCP sessions cannot be called as steps yet; the account layer for them stays a facts document.
- Probes that confirm a behavior by running inference (for example a rejected control returning 400) cost money and are not included.
- Which Arazzo runners implement 1.1 has not been checked.
