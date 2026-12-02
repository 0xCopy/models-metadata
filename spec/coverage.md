# Coverage of client and registry model configuration

Each row of `coverage/harnesses.json` is one field of a client's or a registry's per-model or per-provider configuration, read at a pinned commit or docs page, with the facts path that carries it. `coverage/litellm-keys.json` does the same for every key that occurs in LiteLLM's price file.

| Source | Fields | Pinned at |
| --- | --- | --- |
| models.dev (registry) | 64 | anomalyco/models.dev 9c5b68f6, `packages/core/src/schema.ts`, `schema-v2.ts` |
| LiteLLM (registry) | all 285 keys of 7,234 entries | BerriAI/litellm d128bf5d, `model_prices_and_context_window.json` (sha256 363e6ef4…) |
| Pi | 131 (three independent reads) | earendil-works/pi cdb4803d, `packages/ai/src/types.ts`, `model-schema.ts`, `compat-schema.ts`; docs `models-configuration.md` 1.5.2 |
| OpenAI Codex CLI | 67 | openai/codex 1df7f6d4, `config_toml.rs`, `model-provider-info`, `openai_models.rs`; the cached model catalog |
| Claude Code | 31 | code.claude.com model-config and env-vars pages |
| Gemini CLI | 16 | google-gemini/gemini-cli d2d10b90 |
| Aider | 31 | Aider-AI/aider 5dc9490b, `model-settings.yml`, `model-metadata.json` |
| opencode | 28 | sst/opencode b9cc1597, `config/provider.ts`, `variant.ts` |
| Cline, Roo Code, Kilo Code | 20, 23, 6 | cline fa6a3452, Roo-Code b867ec91, kilocode d1c58e8f |
| Continue | 29 | continuedev/continue 5522c6f4, `config-yaml/src/schemas/models.ts` |
| Goose | 15 | block/goose `model_config.rs` |
| Zed | 22 | zed `crates/language_models` settings |

Status is the reader's finding against the schema before this revision: `covered`, `partial` (a path exists but loses information), `missing`, or `client_policy` (the client's own choice: retry counts, compaction thresholds, which model serves which role, display names, credential storage). Client policy has no field, by rule.

## What this revision added, and who needed it

| Field | Needed by |
| --- | --- |
| `scope.wire` | Pi `api`, opencode `npm`, Cline `apiFormat`, Kilo `ai_sdk_provider`, Continue `useResponsesApi`, Zed `chat_completions`, Codex `wire_api`, LiteLLM `use_openai_responses_path` |
| `identity.type`, `updated`, `license`, `canonical` | models.dev `type`, `last_updated`, `license`, `canonical_model_id`; LiteLLM `mode`, `alias_of` |
| `access.query`, `body`, `regions`, `catalog_url`, `endpoints` | Codex `query_params`, `model_catalog_url`; models.dev `provider.body`; LiteLLM `supported_regions`, `supported_endpoints` |
| `limit.pdf`, `image.min_*`, `stop_sequences`, `audio_seconds`, `video_seconds` | models.dev v2 image and PDF limits; Continue `maxStopWords`; Aider and LiteLLM media limits |
| `reasoning.modes`, `in_text_tag`, `budget.default`, `display.support` | LiteLLM `supports_adaptive_thinking`, `reasoning_modes`; Claude Code adaptive thinking; Aider `reasoning_tag`; Codex reasoning summary support |
| `function_calling.available`, `schema_defs`, `schema_keywords`, `with_hosted_tools`, `overhead_tokens`, `tool_formats` | models.dev `tool_call`, `tools.freeform`; LiteLLM `supports_tool_schema_defs`, `supports_all_json_schema_keywords`, `supports_search_tools_with_functions`, `tool_use_system_prompt_tokens`; Codex `apply_patch_tool_type` |
| `messages.media_placement` | models.dev v2 `compatibility.media_input`, Pi `imageInput` |
| `caching.<mode>.targets`, `max_breakpoints` | models.dev v2 cache; Roo `cachableFields`, `maxCachePoints`; Pi `cacheControlFormat`; Zed `cache_configuration` |
| `pricing.tokens.modalities` | LiteLLM audio, image and video token rates; models.dev audio costs; Pi `cost.imageOutput` |
| `pricing.tokens.cache_write.unspecified` | every client with one cache-write price and no lifetime (Pi, opencode, Cline, Aider, LiteLLM) |
| override conditions `up_to_input_tokens`, `service_tier`, `mode`, `batch`, `thinking`, `region`, `utc_hours`, `utc_days` | models.dev v2 `when`; LiteLLM `_priority`, `_flex`, `_batches`, `tiered_pricing`, `off_peak_pricing`; Cline thinking output price; Roo `longContextPricing` |
| `pricing.calls_per`, `free_calls`, `storage.gb_day`, credit `currency` | models.dev web search per 1,000; LiteLLM `search_free_requests`, `file_search_cost_per_gb_per_day`, DBU rates |
| `batch` | models.dev `capabilities.batch`; LiteLLM and Aider batch rates |
| `modes` | models.dev `experimental.modes`; Claude Code fast mode and 1M context; Zed `supports_fast_mode` |
| `embeddings` | LiteLLM `output_vector_size`; Continue `embedOptions` |

Borrowed rather than invented: the model `type` values, cache `targets`, image and PDF limit names, override condition names and `modes` come from models.dev v2. Where models.dev uses an operator per condition (`gt`, `in`), this schema gives each condition one fixed meaning (`above_input_tokens` is greater-than, `up_to_input_tokens` is at-most, the rest are equality) so a reader selects overrides with plain jq, without evaluating operators.

Not added: a model's benchmark scores (they belong to the benchmarks spec), a tool-specific token rate (LiteLLM `computer_use_input_cost_per_1k_tokens`: describe the tool as its own route), and client-side token counting heuristics (LiteLLM `token_count_*`).

`tests/test_coverage.py` fails when a gap row has no facts path, when a LiteLLM key has no mapping, or when a path names a section or member the schema does not have.
