# Xiaomi MiMo: publish each model's facts in its /v1/models listing

- Upstream spec: Xiaomi MiMo API docs https://mimo.mi.com/docs (OpenAI- and
  Anthropic-compatible at api.xiaomimimo.com/v1, with a List Models endpoint;
  current models are the mimo-v2.6 series).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json mimo-v2.6-pro` prints `{"model":"mimo-v2.6-pro","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Issue: https://github.com/XiaomiMiMo/MiMo-Skills/issues/11
- Draft PR: https://github.com/XiaomiMiMo/MiMo-Skills/pull/10

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
