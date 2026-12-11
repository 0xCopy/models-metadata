# StepFun: publish each Step model's facts in its models listing

- Upstream spec: StepFun docs https://platform.stepfun.ai/docs (OpenAI- and
  Anthropic-compatible APIs at api.stepfun.ai/v1 and /step_plan/v1; current
  models include step-5).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json step-5` prints
  `{"model":"step-5","layer":"model","context":131072,"output":8192}` with
  digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
