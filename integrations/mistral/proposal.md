# Mistral AI: publish each model's facts in its /v1/models listing

- Upstream spec: Mistral API OpenAPI at https://docs.mistral.ai/openapi.yaml
  (`GET /v1/models` list_models, model cards carry `max_context_length`),
  docs repo `mistralai/platform-docs-public`; client `mistralai/mistral-vibe`.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits follow the spec's own
  `open-mistral-7b` example value).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts; publishing must not fail
  the listing (H5). Client side precedence is C4: user config > facts >
  bundled defaults.
- Verification: `bun client/check.ts server/listing.json open-mistral-7b`
  prints `{"model":"open-mistral-7b","layer":"model","context":32768}` with
  digest and size verified.

- Issue: https://github.com/mistralai/mistral-vibe/issues/1811
- Example branch (draft PR creation permission-blocked for this token):
  https://github.com/jnorthrup/mistral-vibe/tree/models-metadata

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
