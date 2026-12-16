# Upstage: publish each Solar model's facts in its models listing

- Upstream spec: Upstage console docs https://console.upstage.ai (model
  catalog publishes per-model context length and max output tokens;
  OpenAI-compatible API at api.upstage.ai/v1).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; limits follow the docs' model catalog).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json solar-pro-4` prints
  `{"model":"solar-pro-4","layer":"model","context":512000,"output":128000}`
  with digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
