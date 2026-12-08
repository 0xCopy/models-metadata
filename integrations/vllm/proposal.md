# vLLM: the grammar in /v1/models

- Upstream: `vllm-project/vllm`, tip `2314587` (main).
- Deliverable: `models-metadata.patch`.
- Integration point: `show_available_models` in `vllm/entrypoints/openai/models/api_router.py`:
  `attach_metadata(models_.model_dump())`. No core file changes.
- Behavior: `vllm/entrypoints/openai/models/metadata.py` adds `describedby` (the grammar's OCI
  descriptor) to every model card and logs a warning per key outside the grammar. It never raises.
  `metadata_grammar.py` is the generated table plus its digest, size and URL.
- Verification: the module was exercised in a stub package (the real import needs vLLM's compiled
  extension): the descriptor is attached to each card, warns nothing, and an unknown key warns
  `describedby.bogus`. `git apply --check --reverse` passes. The unit test at
  `tests/entrypoints/openai/models/test_metadata.py` was not run in this checkout.

- Draft PR: https://github.com/vllm-project/vllm/pull/71693
