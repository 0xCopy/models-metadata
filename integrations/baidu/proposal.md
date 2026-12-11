# Baidu Qianfan: publish each model's facts in its /v2/models listing

- Upstream spec: Qianfan API reference https://cloud.baidu.com/doc/qianfan-api/s/Dmba8k71y
  (`GET qianfan.baidubce.com/v2/models` already returns `context_length`,
  `max_tokens`, pricing and status per model).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture follows the docs' response example).
- Integration point (host side): the `/v2/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json ernie-4.0-turbo-8k`
  prints `{"model":"ernie-4.0-turbo-8k","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Issue: https://github.com/baidubce/qianfan-deepresearch/issues/2
- Draft PR: https://github.com/baidubce/qianfan-deepresearch/pull/1

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
