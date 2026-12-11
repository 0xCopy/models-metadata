# Relace: publish each hosted model's facts in its /v1/models listing

- Upstream spec: Relace API OpenAPI https://docs.relace.ai/api-reference/open-models/list-models
  (`GET /v1/models` on models.relace.ai returns each hosted model's context
  limit, modalities and prices; docs table publishes e.g.
  deepseek-ai/DeepSeek-V4-Flash-0731 at 1M context).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; context follows the docs' model table).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json deepseek-ai/DeepSeek-V4-Flash-0731`
  prints `{"model":"deepseek-ai/DeepSeek-V4-Flash-0731","layer":"model","context":1000000,"output":8192}`
  with digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
