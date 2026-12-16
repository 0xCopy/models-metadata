# Liquid AI: publish each LFM model's facts in its /openai/v1/models listing

- Upstream spec: Liquid API docs https://docs.liquid.ai/api/models (model
  table publishes per-model context windows; `GET /openai/v1/models` returns
  the callable models).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; context follows the docs' model table).
- Integration point (host side): the `/openai/v1/models` response builder —
  one descriptor per item from the route's own facts (H1-H5); client
  precedence is C4.
- Verification: `bun client/check.ts server/listing.json lfm3-1.7b` prints
  `{"model":"lfm3-1.7b","layer":"model","context":128000,"output":4096}` with
  digest and size verified.

- Issue: https://github.com/Liquid-ai/Plankton/issues/65
- Draft PR: https://github.com/Liquid-ai/Plankton/pull/64

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
