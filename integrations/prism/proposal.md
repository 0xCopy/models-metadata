# Prism Inference: publish each served model's facts in its /models listing

- Upstream spec: Prism docs https://docs.prisminference.com (public Models API
  at api.prisminference.com/models, no key required; model table publishes
  per-model context — deepseek-v4.1-flash at 1M).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; context follows the docs' model table).
- Integration point (host side): the `/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json deepseek-v4.1-flash`
  prints `{"model":"deepseek-v4.1-flash","layer":"model","context":1000000,"output":8192}`
  with digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
