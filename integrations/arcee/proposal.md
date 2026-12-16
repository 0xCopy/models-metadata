# Arcee AI: publish each model's facts in its /api/v1/models listing

- Upstream spec: Arcee API reference https://docs.arcee.ai/api-reference/models
  (`GET /api/v1/models` already returns `context_length` and
  `max_output_length` per model, OpenRouter-provider shape).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json arcee-blitz` prints `{"model":"arcee-blitz","layer":"model","context":131072,"output":8192}` with
  digest and size verified.

- Issue: https://github.com/arcee-ai/mergekit/issues/743
- Draft PR: https://github.com/arcee-ai/mergekit/pull/742

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
