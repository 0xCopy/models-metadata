# Aleph Alpha: publish each Luminous model's facts in its models listing

- Upstream spec: Aleph Alpha API docs https://docs.aleph-alpha.com
  (`GET /models_available` currently lists available models — the docs mark
  that interface deprecated in favour of newer surfaces — and `POST /complete`
  serves the Luminous family); client `Aleph-Alpha/aleph-alpha-client`.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the models listing response — one descriptor
  per item from the route's own facts (H1-H5); client precedence is C4.
- Verification: `bun client/check.ts server/listing.json luminous-extended`
  prints `{"model":"luminous-extended","layer":"model","context":131072,"output":8192}`
  with digest and size verified.

- Example branch (upstream client repo is archived/read-only, nothing fileable):
  https://github.com/jnorthrup/aleph-alpha-client/tree/models-metadata

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
