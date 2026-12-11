# Databricks Foundation Model APIs: publish each endpoint model's facts

- Upstream spec: Databricks Foundation Model REST API reference
  https://docs.databricks.com/aws/en/machine-learning/foundation-model-apis/api-reference
  (OpenAI-compatible chat/completions/responses over serving endpoints;
  supported-models list publishes per-model limits).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the serving-endpoint model listing a client
  already reads — one descriptor per item from the route's own facts
  (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json databricks-meta-llama-3-3-70b-instruct`
  prints `{"model":"databricks-meta-llama-3-3-70b-instruct","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Issue: https://github.com/databricks-academy/llm-foundation-models/issues/8
- Draft PR: https://github.com/databricks-academy/llm-foundation-models/pull/7

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
