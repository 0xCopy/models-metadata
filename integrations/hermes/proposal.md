# Hermes plugin: models-metadata

- Upstream: `NousResearch/hermes-agent`, tip `7c1cc32e` (main). (First cut was written against
  `823f78ec`; the plugin is standalone and unaffected by host-tree movement.)
- Deliverable: a standalone plugin, `models-metadata/` (plugin.yaml, `__init__.py`, `oracle.py`,
  `grammar.v0.paths.tsv`, README.md). Installed into `~/.hermes/plugins/`; no change to the host tree.
- Integration point: `ctx.register_tool` in `register(ctx)` (the plugin API in
  `hermes_cli/plugins_context.py`), toolset `models_metadata`, tool `models_metadata`.
- Behavior: `action=validate_facts` checks one facts document, `action=validate_listing` checks only
  the `describedby` extension of a listing item (or a `{data: [...]}` body), `action=grammar` lists
  the known paths, and `action=capture_check` checks a per-provider capture against a candidate
  route (scope pairing, `credentials_required`, exhausted quota windows) and returns pre-emption
  findings. Warnings/findings only; the tool never raises and never changes the document.
- Verification: the plugin was imported as a package with a stub context; `register` registered
  `models_metadata`, and the handlers returned no warnings for a clean example, the expected paths
  for `grammar`, and a warning for an out-of-grammar key. `capture_check` was exercised against the
  patched examples (`openai.gpt-6.1-sol.codex.json`, `openrouter.claude-sonnet-5.5.json`) with
  matching and spliced/credentialless routes.
- Picker wiring (0.3.0): `register` also installs `wire.install()`, which makes the same 24h
  `/models` cache the source of `hermes_cli.models.provider_model_ids` /
  `cached_provider_model_ids` (filtered to chat-capable items by `selectable_models`) and fills
  context/capability/model-info lookups from each listing item's metadata, keeping Hermes' own
  function as fallback when no listing is reachable. Verified in a Hermes process: `nvidia`
  listing (33 items, 4 carrying metadata) filtered to 21 picker models; `build_models_payload`
  NVIDIA row carried 21 live models; `context_window` / `get_model_info` / `get_model_capabilities`
  for `moonshotai/kimi-k3.1-pro` and `qwen/qwen4-35b-a3b` resolved 1,048,576 from the cached
  `context_window` metadata. Spec tests: `python3 -m pytest tests -q` (81 passed).

## Per-provider capture findings (why capture_check exists)

Hermes provider handling produced three session-poisoning failures that a per-provider capture
pre-empts; host-side fixes landed in NousResearch/hermes-agent #165560 and #165570. The capture
surfaces are the spec additions in this proposal's companion spec change
(`access.credentials_required`, `rate_limits.windows[].scope`/`exhausted`, profile.md
"Per-provider capture"):

- **Quota-locked session** (#117806; fix `42abb5933b`, then config knob `1c580a4686` =
  `fallback.quota_wall_failfast_seconds`): a Codex `usage_limit_reached` 429 resetting in
  ~3.6 days burned 3 same-provider retries, then the session died on the primary while a healthy
  fallback chain sat unused. Capture: `windows[{name: usage_limit, period: P7D, used_percent: 100,
  exhausted: true, scope: account, resets_at: ...}]`, `basis: reported` — see
  `examples/facts/openai.gpt-6.1-sol.codex.json`. The host switches on the first failure when the
  reset lies beyond its retry horizon.
- **Keyless pin, generic detonation** (fix `c63d0b158d`): a session-only `/model` switch to
  OpenRouter with no key in the gateway profile's scope succeeded with `api_key=""`, then `/retry`
  failed as `ProviderNotConfiguredError: No LLM provider configured... Run hermes setup`. Capture:
  `access.credentials_required: true` on the OpenRouter provider layer — see
  `examples/facts/openrouter.claude-sonnet-5.5.json`. The host must resolve a credential before
  pinning the route, and says so at switch time.
- **Resume poisoning** (fix `31051c6dee`): CLI `--resume`/mid-chat `/resume` kept ambient
  (config-default) credentials under the stored route's provider/model when re-resolution failed,
  and the mismatched triple persisted back into the session row's `gateway_runtime`, so fixing the
  config default never healed the session. Capture rule: provider/base_url/model come from one
  capture (one record) whole; on any leg's disagreement the capture wins or the route is not
  restored — never spliced. `capture_check` reports exactly those disagreements.

- Draft PR: https://github.com/NousResearch/hermes-agent/pull/163724
