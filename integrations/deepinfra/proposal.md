# DeepInfra: publish each served model's facts in its models listing

- Upstream surface: DeepInfra inference docs https://deepinfra.ai/docs/inference
  (OpenAI-compatible API at https://api.deepinfra.com/v1/openai; model catalog
  at deepinfra.com/models).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5), so clients learn the window the
  deployment actually serves; client precedence is C4.
- Verification: `bun client/check.ts server/listing.json meta-llama/Llama-3.3-70B-Instruct`
  prints `{"model":"meta-llama/Llama-3.3-70B-Instruct","layer":"model","context":131072}`
  with digest and size verified.

- Fixture status: rebuilt on 2026-12-11 from the host's public listing at https://api.deepinfra.com/openrouter/models, no key: every value in facts.json is what that response says for this model. Re-fetch to check.
