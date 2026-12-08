# mods: read the route's own facts into per-model input limits

- Upstream: `charmbracelet/mods`, provider configuration in mods.yml
  (`apis:` entries declare per-model fields today, including the client-side
  `max-input-chars` truncation limit).
- Deliverables: `client/check.ts` (reference client, bun/node, no dependencies)
  and `server/` (a listing item whose `describedby` carries a model-layer
  facts document inline, contract H4 — the spec repo's OpenAI example listing
  reused as the fixture).
- Integration point: filling a provider's `models:` map — facts
  `limit.context`/`limit.output` would populate the per-model limits mods
  declares by hand today, under explicit config overrides (contract C4).
- Behavior: decode `describedby` data, verify size and sha256 over the exact
  bytes, read limits type-checked; any failure is a warning and behavior is
  unchanged (C1-C5).
- Verification: `bun client/check.ts server/listing.json gpt-6.1-sol` prints
  `{"model":"gpt-6.1-sol","layer":"model","context":1050000,"output":128000}`
  with digest and size verified. Not wired into a mods checkout; the checker
  is the contract logic the provider-config path would call.

- Example branch (upstream repo is archived/read-only, nothing fileable):
  https://github.com/jnorthrup/mods/tree/models-metadata
