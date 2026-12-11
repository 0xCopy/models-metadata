# Cerebras Inference: publish each served model's facts in its /v1/models listing

- Upstream spec: Cerebras Inference docs https://inference-docs.cerebras.ai
  (public OpenAPI at /api-reference/openapi.yaml; `GET /v1/models` and the
  unauthenticated `/public/v1/models` catalog with pricing/capabilities);
  SDK `Cerebras/cerebras-cloud-sdk-python`.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; rebuilt from the live listing, see Fixture status).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json gpt-oss-120b` prints
  `{"model":"gpt-oss-120b","layer":"model","context":131072,"output":40960}` with
  digest and size verified.

- Issue: https://github.com/Cerebras/cerebras-cloud-sdk-python/issues/21
- Example branch (draft PR creation permission-blocked for this token):
  https://github.com/jnorthrup/cerebras-cloud-sdk-python/tree/models-metadata

- Fixture status: rebuilt on 2026-12-11 from the host's public listing at https://api.cerebras.ai/public/v1/models, no key: every value in facts.json is what that response says for this model. Re-fetch to check.
