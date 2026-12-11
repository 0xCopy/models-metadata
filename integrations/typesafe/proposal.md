# TypeSafe: publish each Jev model's facts in its /v1/models listing

- Upstream spec: TypeSafe API OpenAPI https://docs.typesafe.ai/api/list-models
  (`GET /v1/models` on api.typesafe.ai lists model names/aliases with release
  dates; docs publish per-model context limits — Jev 1.14 defaults to 64k
  per-request); SDKs `typesafe-ai/typesafe-sdk-python`, `typesafe-ai/typesafe-sdk-js`.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; context follows the docs' Jev 1.14 limits).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json jev-1.14.0` prints
  `{"model":"jev-1.14.0","layer":"model","context":65536,"output":4096}` with
  digest and size verified.

- Issue: https://github.com/typesafe-ai/typesafe-sdk-python/issues/29
- Example branch (draft PR creation permission-blocked for this token):
  https://github.com/jnorthrup/typesafe-sdk-python/tree/models-metadata

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
