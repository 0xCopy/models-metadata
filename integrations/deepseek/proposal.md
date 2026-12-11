# DeepSeek: publish each model's facts in its /models listing

- Upstream spec: DeepSeek API docs https://api-docs.deepseek.com/api/list-models
  (`GET /models` already returns `context_window`, `max_output_tokens` and
  modalities per model — the native fields this spec carries as facts).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the `/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4: user config > facts > bundled defaults.
- Verification: `bun client/check.ts server/listing.json deepseek-v4-pro`
  prints `{"model":"deepseek-v4-pro","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Issue: https://github.com/deepseek-ai/awesome-deepseek-integration/issues/842

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
