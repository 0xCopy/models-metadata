# Cohere: publish each model's facts in its models listing

- Upstream spec: Cohere API docs https://docs.cohere.com (Models endpoints for
  the Command/Embed/Rerank families); SDK `cohere-ai/cohere-python`.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json command-a-03-2025`
  prints `{"model":"command-a-03-2025","layer":"model","context":128000,"output":4096}`
  with digest and size verified.

- Issue: https://github.com/cohere-ai/cohere-python/issues/846
- Draft PR: https://github.com/cohere-ai/cohere-python/pull/845

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
