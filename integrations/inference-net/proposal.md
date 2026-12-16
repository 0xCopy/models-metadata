# Inference.net: publish each served model's facts in its /v1/models listing

- Upstream spec: Inference.net API docs https://inference.net/docs/api/quickstart
  (OpenAI-compatible API at api.inference.net/v1; `GET /v1/models` already
  returns per-model `contextWindow`/`maxOutputTokens` fields).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; context follows the docs' model catalog).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json glm-5.2` prints
  `{"model":"glm-5.2","layer":"model","context":1000000,"output":8192}` with
  digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
