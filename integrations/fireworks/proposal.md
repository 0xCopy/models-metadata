# Fireworks AI: publish each served model's facts in its models listing

- Upstream surface: Fireworks API docs https://docs.fireworks.ai
  (OpenAI-compatible `https://api.fireworks.ai/inference/v1`, model ids like
  `accounts/fireworks/models/gpt-oss-120b`); cookbook `fw-ai-external/cookbook`.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5), so clients learn the window the
  deployment actually serves; client precedence is C4.
- Verification: `bun client/check.ts server/listing.json accounts/fireworks/models/gpt-oss-120b`
  prints `{"model":"accounts/fireworks/models/gpt-oss-120b","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Issue: https://github.com/fw-ai-external/cookbook/issues/763
- Draft PR: https://github.com/fw-ai-external/cookbook/pull/762

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
