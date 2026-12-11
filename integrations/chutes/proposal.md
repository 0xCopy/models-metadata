# Chutes: publish each served model's facts in its /v1/models listing

- Upstream surface: Chutes starter guide https://chutes.ai/docs/guides/starter-guide
  (OpenAI-compatible API at llm.chutes.ai/v1; public discovery at
  `GET /v1/models` with context/prices/modalities).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; the fixture was rebuilt from the live listing, see Fixture status).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts (H1-H5), so clients learn
  the window the serving chute actually offers; client precedence is C4.
- Verification: `bun client/check.ts server/listing.json deepseek-ai/DeepSeek-V4-Flash-0731-TEE`
  prints `{"model":"deepseek-ai/DeepSeek-V4-Flash-0731-TEE","layer":"model","context":1048576,"output":131072}`
  with digest and size verified.

- Issue: https://github.com/chutesai/chutes/issues/80
- Draft PR: https://github.com/chutesai/chutes/pull/79

- Fixture status: rebuilt on 2026-12-11 from the host's public listing at https://llm.chutes.ai/v1/models, no key: every value in facts.json is what that response says for this model. Re-fetch to check.
