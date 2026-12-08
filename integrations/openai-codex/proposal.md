# OpenAI Codex CLI: read the route's own facts from the listing

- Upstream: `openai/codex`, mapped at `1df7f6d4` (codex-rs/config/src/config_toml.rs,
  codex-rs/model-provider-info/src/lib.rs, codex-rs/protocol/src/openai_models.rs,
  codex-rs/models-manager/models.json).
- Deliverables: `client/check.py` (reference client, stdlib only) and `server/`
  (a listing item whose `describedby` carries the model-layer facts document
  `examples/facts/openai.gpt-6.1-sol.model.json` inline, contract H4).
- Integration point: where the catalog's `context_window` is read
  (openai_models.rs `catalog context_window -> limit.context`;
  `model_context_window` in config_toml.rs is the user override). Precedence is
  exactly the contract's C4: `model_context_window` (user) > facts > bundled catalog.
- Behavior: decode `describedby` data, verify size and sha256 over the exact bytes,
  read `limit.context`/`limit.output` type-checked; any failure is a warning and the
  client behaves as it does today (C1-C5). Native listing members are untouched.
- Verification: `check.py server/listing.json` prints
  `{"model": "gpt-6.1-sol", "layer": "model", "context": 1050000, "output": 128000}`
  with digest and size verified. Not wired into a Codex checkout; the checker is the
  contract logic the models-manager load path would call.

- Issue: https://github.com/openai/codex/issues/66397
- Example branch (draft PR creation permission-blocked for this token):
  https://github.com/jnorthrup/codex/tree/models-metadata
