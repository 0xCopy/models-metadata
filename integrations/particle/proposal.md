# Particle AI: publish each model's facts in its /v1/models listing

- Upstream spec: Particle Inference API docs https://docs.particle.ai/models-endpoint
  (`GET https://api.particle.ai/v1/models` already returns `context_window`
  and `max_output_tokens` per model; particle-ai/particle-1 at 1,048,576).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; limits follow the docs' models endpoint).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json particle-ai/particle-1`
  prints `{"model":"particle-ai/particle-1","layer":"model","context":1048576,"output":131072}`
  with digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
