# Writer: publish each Palmyra model's facts in its /v1/models listing

- Upstream spec: Writer API OpenAPI at https://dev.writer.com/api-reference/completion-api/list-models
  (`GET /v1/models` on api.writer.com; Palmyra X6 publishes a 1M token context).
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; context follows the docs' Palmyra X6 page).
- Integration point (host side): the `/v1/models` response builder — one
  descriptor per item from the route's own facts (H1-H5); client precedence
  is C4.
- Verification: `bun client/check.ts server/listing.json palmyra-x6` prints
  `{"model":"palmyra-x6","layer":"model","context":1000000,"output":8192}` with
  digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
