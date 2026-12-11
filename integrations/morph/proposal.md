# Morph: publish each model's facts in its /v1/models listing

- Upstream spec: Morph API reference https://docs.morphllm.com (OpenAI-compatible
  API at api.morphllm.com/v1 with a List Models endpoint at `GET /v1/models`;
  models such as morph-v3-fast served behind it).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json morph-v3-fast` prints
  `{"model":"morph-v3-fast","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Issue: https://github.com/morphllm/opencode-morph-plugin/issues/33
- Draft PR: https://github.com/morphllm/opencode-morph-plugin/pull/32

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
