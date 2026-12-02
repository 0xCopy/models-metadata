# Code generation contract

A generator reads route profiles and writes code a client calls when it sends inference.
The generated code holds no provider data of its own: every value comes from the profile, and
the profile comes from the provider's listing through its `describedby` token. There are two
generators, one per target language, and both must pass the same vectors
(`codegen/vectors.json`).

| Generator | Writes | Runs on |
| --- | --- | --- |
| `generators/python` | one Python module per route | Python 3.10+, standard library only |
| `generators/js` | one ES module (`.mjs`) per route | Node 20+, built-ins only |

## Input

1. `--listing <file or URL>`: a models listing (`{"data": [...]}`). For each model whose
   `describedby` holds a descriptor with media type `application/vnd.oai.workflows+json`
   (any `version` parameter), fetch `urls[0]` and check its sha256 and size against the
   descriptor; a mismatch is an error, never a warning. Then resolve each workflow of that
   document statically, as `scripts/resolve.py` does: a step whose operation is `getFacts` on
   a source description of type `openapi` is answered by fetching the facts document from that
   OpenAPI's first server URL and the operation's path (relative URLs resolve against the
   document that names them); every workflow output that needs another step is listed in
   `live`. Layers merge least specific first with jq `*` semantics.
2. `--effective <dir>`: already resolved files, the shape in `examples/effective/`.

`--out <dir>` names the output directory. `--check` exits 1 when the output would change.
Output is deterministic: keys sorted, no timestamps.

## Output: one module per route

The route id is the effective file's stem (`openai.api`). Python module names replace every
character outside `[A-Za-z0-9_]` with `_`; JS files keep the id and add `.mjs`.

Each module exports:

| Python | JS | Value |
| --- | --- | --- |
| `PROFILE` | `PROFILE` | the effective profile |
| `LAYERS` | `LAYERS` | the layers it was merged from |
| `LIVE` | `LIVE` | output paths only a workflow run can fill |
| `WORKFLOW` | `WORKFLOW` | `arazzo/<route>/arazzo.json#<workflowId>` |
| `DIGEST` | `DIGEST` | `sha256:<hex>` of the Arazzo document, or `null` from `--effective` |
| `shape_request(body, reasoning=None, service_tier=None)` | `shapeRequest(body, {reasoning, service_tier})` | see below |
| `cost(usage, service_tier=None, batch=False, regional=False)` | `cost(usage, {service_tier, batch, regional})` | see below |
| `limits()` | `limits()` | `{context, input, output}` from `limit`, `null` when absent |

Neither function changes its arguments.

### shape_request

Returns `{body, headers, missing_headers, dropped, unsupported}`.

- `controls`: every top-level body field named in `controls` whose `support` is `rejected`,
  `unsupported` or `ignored` is removed, and reported in `dropped` as `{field, support}`, in
  the profile's key order.
- `access.headers`: a string value goes into `headers`; a `null` value is a header the caller
  supplies (a credential), listed sorted in `missing_headers`.
- `reasoning`: when a level is given:
  - no `reasoning.param` → unsupported, `why: "no reasoning.param"`;
  - `reasoning.remap` has the level: its value is sent; `null` → unsupported, `why: "remapped to null"`;
  - otherwise the level must be in `reasoning.levels`; `levels` absent →
    unsupported, `why: "levels unknown"`; not listed → unsupported, `why: "not in levels"`;
  - the value is written at the JSON Pointer `reasoning.param`, creating objects on the way.
- `service_tier`: when given, it must be in `service_tiers.available` and is written at
  `service_tiers.param`; otherwise unsupported, `why: "not available"` or `"no service_tiers.param"`.
- `streaming.usage_param`: when `body.stream` is `true`, `true` is written at that pointer.

`unsupported` items are `{what, value, why}` with `what` one of `reasoning`, `service_tier`.

### cost

`usage` holds counts: `input` (uncached input tokens), `output` (including reasoning tokens
unless `reasoning` is given), `reasoning`, `cache_read`, and `cache_write` keyed by lifetime
(ISO 8601, `PT5M`). Returns `{amount, currency, basis, unknown}`; `amount` is `null` whenever
`unknown` is not empty. Absent means unknown, so a price the profile does not give is never
taken as zero.

1. `pricing.tokens` absent → unknown `"no token prices"`; `null` → unknown
   `"tokens null: billing <pricing.billing>"`.
2. The prompt size is `input + cache_read + sum(cache_write)`.
3. Rates start from `pricing.tokens`; each entry of `overrides`, in order, whose conditions
   all hold merges its rates over them (jq `*`). Conditions: `above_input_tokens` (prompt size
   greater), `up_to_input_tokens` (at most), `service_tier`, `mode`, `region` (equal to the
   argument of that name), `batch`, `thinking` (equal; `thinking` is `reasoning` given).
4. Amount = Σ count × rate ÷ `per` over `input`, `output`, `cache_read`, each `cache_write`
   lifetime (rate from that key, else the `unspecified` key), and `reasoning` (its own rate,
   else the output rate). A count above zero with no rate → unknown `"no <name> rate"`, or
   `"no cache_write rate for <lifetime>"`.
5. Multipliers: `service_tier` → `service_tiers.price_multiplier[tier]`; `batch` →
   `batch.price_multiplier`; `regional` → `pricing.regional_multiplier`. A requested one the
   profile lacks → unknown `"no price_multiplier for service_tier <tier>"`,
   `"no batch.price_multiplier"` or `"no pricing.regional_multiplier"`.

Amounts are floats; the vectors compare them within 1e-12 relative.

## Vectors

`codegen/vectors.json` lists cases `{id, route | profile, call, args, expect}`. `route` names a
file in `examples/effective/`; `profile` carries an effective profile inline for behaviour no
example exercises. Each generator's tests generate the modules and run every case through them.
