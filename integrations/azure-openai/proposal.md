# Azure OpenAI: publish each deployment model's facts in its models listing

- Upstream spec: Azure OpenAI REST API reference (learn.microsoft.com,
  specifications in `Azure/azure-rest-api-specs` specification/ai/data-plane).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the data-plane models listing — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4: user configuration > facts > bundled defaults.
- Verification: `bun client/check.ts server/listing.json gpt-4o` prints `{"model":"gpt-4o","layer":"model","context":128000,"output":16384}` with
  digest and size verified.

- Issue: https://github.com/Azure/azure-rest-api-specs/issues/48816

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
