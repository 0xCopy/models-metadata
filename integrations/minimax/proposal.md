# MiniMax: publish each model's facts in its models listing

- Upstream spec: MiniMax API docs https://platform.minimax.io/docs/api-reference/api-overview
  (model table with per-model context windows; OpenAI- and Anthropic-compatible
  access); issues via `MiniMax-AI/MiniMax-M2` per the docs.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; context follows the docs' model table).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json MiniMax-M3` prints `{"model":"MiniMax-M3","layer":"model","context":1000000,"output":8192}` with
  digest and size verified.

- Issue: https://github.com/MiniMax-AI/MiniMax-M2/issues/137

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
