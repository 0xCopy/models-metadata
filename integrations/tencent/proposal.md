# Tencent Hunyuan: publish each model's facts in its models listing

- Upstream spec: Tencent Cloud Hunyuan docs https://tencentcloud.com/document/product/647/79679
  (OpenAI-compatible endpoint `hunyuan.cloud.tencent.com/openai/v1`, model ids
  such as `hunyuan-2.0-thinking-20251109`).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response behind the
  OpenAI-compatible endpoint — one descriptor per item from the route's own
  facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json hunyuan-2.0-thinking-20251109`
  prints `{"model":"hunyuan-2.0-thinking-20251109","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
