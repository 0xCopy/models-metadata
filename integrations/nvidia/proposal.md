# NVIDIA NIM: publish each served model's facts in its /v1/models listing

- Upstream surface: NVIDIA NIM APIs at https://integrate.api.nvidia.com/v1
  (OpenAI-compatible chat/models endpoints, catalog at build.nvidia.com);
  self-hosted NIM containers serve the same shape.
- Deliverables: `client/check.ts` (reference client, bun/node) and `server/`
  (a listing item whose `describedby` carries a model-layer facts document in
  the published shape, contract H4; fixture limits are illustrative).
- Integration point (host side): the NIM `/v1/models` response — one
  descriptor per item from the serving container's own facts (H1-H5), so a
  client learns the window the container actually serves (incl. `--max-model-len`)
  instead of a catalog default; client precedence is C4.
- Verification: `bun client/check.ts server/listing.json nvidia/nemotron-3-ultra-550b-a55b`
  prints `{"model":"nvidia/nemotron-3-ultra-550b-a55b","layer":"model","context":256000,"output":8192}`
  with digest and size verified.

- Fixture status: illustrative. Nothing in `server/facts.json` was read from the vendor: context and output are a shape example, marked `basis: assumed`. The capability, reasoning, modality and knowledge-cutoff sections that had been copied from the worked example were removed.
