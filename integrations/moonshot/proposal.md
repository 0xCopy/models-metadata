# Moonshot AI (Kimi): publish each model's facts in its /models listing

- Upstream spec: Kimi API docs https://platform.kimi.ai/docs/api/list-models
  (`GET /models` returns `context_length` and capability flags per model);
  chat docs use `kimi-k3.1-pro` as the current default model.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture context follows the documented
  K3-series completion cap and is otherwise illustrative).
- Integration point (host side): the `/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json kimi-k3.1-pro`
  prints `{"model":"kimi-k3.1-pro","layer":"model","context":1048576,"output":131072}`
  with digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
