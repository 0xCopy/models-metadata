# Claude Code: read the route's own facts from the listing

- Upstream: `anthropics/claude-code`, mapped from the published model-config and
  env-vars docs (aliases, 1M context, compaction — see `spec/coverage.md`).
- Deliverables: `client/check.ts` (reference client, bun/node, no dependencies) and
  `server/` (a listing item whose `describedby` carries the provider-layer facts
  document `examples/facts/anthropic.claude-sonnet-5.5.api.json` inline, contract H4).
- Integration point: where Claude Code resolves a model's usable context for
  compaction/model selection (the documented 1M-context behaviour), facts
  `limit.context` would take precedence over bundled defaults and under explicit
  user configuration (C4).
- Behavior: decode `describedby` data, verify size and sha256 over the exact bytes,
  read limits type-checked; any failure is a warning and the client behaves as it
  does today (C1-C5). Native listing members are untouched.
- Verification: `bun client/check.ts server/listing.json claude-sonnet-5.5` verifies
  digest and size and prints `{"model":"claude-sonnet-5.5","layer":"provider"}`
  (the api-layer document carries no top-level `limit.context`). Claude Code itself
  is a closed client; the checker is the contract logic its model resolution would
  call, exercised against the server fixture.

- Issue: https://github.com/anthropics/claude-code/issues/115181
- Example branch (draft PR creation permission-blocked for this token):
  https://github.com/jnorthrup/claude-code/tree/models-metadata

- Fixture status: facts.json had been committed empty; restored to the last good bytes (ac53262).
