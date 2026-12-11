# IBM watsonx.ai: publish each model's facts in its models listing

- Upstream surface: watsonx.ai foundation-model APIs (docs.cloud.ibm.com,
  GenAI text generation + model catalog); samples `IBM/watsonx-ai-samples`,
  SDK `IBM/watsonx-ai` (`ibm-watsonx-ai`).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing a client already reads —
  one descriptor per item from the route's own facts (H1-H5); client
  precedence is C4.
- Verification: `bun client/check.ts server/listing.json granite-3-3-8b-instruct`
  prints `{"model":"granite-3-3-8b-instruct","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Issue: https://github.com/IBM/watsonx-ai-samples/issues/134
- Draft PR: https://github.com/IBM/watsonx-ai-samples/pull/133

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
