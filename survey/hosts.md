# What model-list APIs publish about context size

Each row was read from the vendor's own reference or the runner's source on 2026-12-11. `verify.sh` re-fetched
every cited page: for 46 of 48 rows the quoted sentence is on the page word for word, for 1 it is the
same words with different punctuation or markup, and for 1 the record says nothing was found, so there is
nothing to check. Where a page does not say what the number counts, the row says `not stated` instead of guessing.
The JSON behind each row is in `records/sources/`.

## Where the number is published, and what it counts

| Source | Kind | Endpoint | Field | Counts | Page |
| --- | --- | --- | --- | --- | --- |
| Aleph Alpha (PhariaInference API) | vendor | `GET {host}/v1/model-settings` | `[].max_context_size` | not stated | [page](https://docs.aleph-alpha.com/COMMON/_attachments/openapi/pharia-inference/v4.7.0.json) |
| Anthropic | vendor | `GET /v1/models` | `data[].max_input_tokens` | input | [page](https://platform.claude.com/docs/en/api/models/list.md) |
| Arcee AI | vendor | `GET /api/v1/models` | `data[].context_length` | not stated | [page](https://api.arcee.ai/openapi.json) |
| Azure OpenAI (Microsoft Foundry Models) | vendor | `GET https://management.azure.com/subscriptions/{subscriptionId}/providers/Microsoft.CognitiveServices/locations/{location}/models (control plane)` | `value[].model.capabilities.maxContextToken (string value inside an open key/value map)` | not stated | [page](https://raw.githubusercontent.com/Azure/azure-cli/2fac01bae297d3d1ec467b09edd6c675e74494b3/src/azure-cli/azure/cli/command_modules/cognitiveservices/tests/latest/recordings/test_cognitiveservices_list_models.yaml) |
| Baidu AI Cloud Qianfan (百度千帆) v2 API | vendor | `GET https://qianfan.baidubce.com/v2/models` | `data[].context_length` | total | [page](https://cloud.baidu.com/doc/qianfan-api/s/Dmba8k71y) |
| Baseten Model APIs | vendor | `GET https://api.baseten.co/v1/model_apis` | `items[].context_length` | not stated | [page](https://docs.baseten.co/reference/management-api/model-apis/gets-all-model-apis.md) |
| Cerebras Inference | vendor | `GET https://api.cerebras.ai/public/v1/models` | `data[].limits.max_context_length` | not stated | [page](https://inference-docs.cerebras.ai/api-reference/models/public-models.md) |
| Chutes | vendor | `GET https://llm.chutes.ai/v1/models` | `data[].context_length` | served | [page](https://chutes.ai/llms-full.txt) |
| Cohere | vendor | `GET /v1/models` | `models[].context_length` | not stated | [page](https://docs.cohere.com/reference/list-models.md) |
| Alibaba Cloud Model Studio (DashScope) | vendor | `GET .../api/v1/models` | `output.models[].model_info.context_window` | total | [page](https://www.alibabacloud.com/help/en/model-studio/list-models.md) |
| DeepInfra | vendor | `GET https://api.deepinfra.com/openrouter/models` | `data[].input_modalities[type=text].supported_inputs.max_context_length.value` | total | [page](https://openrouter.ai/docs/guides/providers/integration.md) |
| DeepSeek | vendor | `GET /models` | `data[].context_window` | total | [page](https://api-docs.deepseek.com/api/list-models.md) |
| Fireworks AI | vendor | `GET https://api.fireworks.ai/v1/accounts/{account_id}/models` | `models[].contextLength` | not stated | [page](https://docs.fireworks.ai/api-reference/list-models.md) |
| Google Gemini API | vendor | `GET /v1beta/models` | `models[].inputTokenLimit` | input | [page](https://aistudio.google.com/api-reference/models.md) |
| Groq (GroqCloud) | vendor | `GET https://api.groq.com/openai/v1/models` | `data[].context_window` | not stated | [page](https://console.groq.com/docs/api-reference.md) |
| Hugging Face Inference Providers router | gateway | `GET https://router.huggingface.co/v1/models` | `data[].providers[].context_length` | served | [page](https://huggingface.co/docs/inference-providers/hub-api.md) |
| IBM watsonx.ai | vendor | `GET /ml/v1/foundation_model_specs` | `resources[].model_limits.max_sequence_length` | total | [page](https://raw.githubusercontent.com/IBM/watsonx-ai-node-sdk/1bae5251b57813b6c7fa35e2fde4a8c97e5b1799/src/types/vml_v1.ts) |
| KoboldCpp | runner | `GET /api/extra/true_max_context_length` | `value` | served | [page](https://raw.githubusercontent.com/LostRuins/koboldcpp/bc74893ef2ea394273bdc0a43bb4368a85d13151/embd_res/kcpp_docs.embd) |
| LiteLLM (proxy /model/info and model_prices_and_context_window.json) | gateway | `GET /v1/model/info (proxy); same keys in the public file model_prices_and_context_window.json` | `data[].model_info.max_input_tokens (proxy); <model_key>.max_input_tokens (file)` | input | [page](https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json) |
| llama.cpp server (llama-server) | runner | `GET /v1/models` | `data[].meta.n_ctx_train` | trained (n_ctx_train); the served per-slot value is meta.n_ctx | [page](https://raw.githubusercontent.com/ggml-org/llama.cpp/d3178706c44cca43ac5f4c37b60715f9aa254938/tools/server/README.md) |
| LM Studio | runner | `GET /api/v1/models` | `models[].max_context_length` | the model's maximum (not stated as trained or loaded) | [page](https://raw.githubusercontent.com/lmstudio-ai/docs/8c7159be3ffe364af10aa8ae6f5a7570e9402089/1_developer/2_rest/list.md) |
| Mistral AI | vendor | `GET /v1/models` | `data[].max_context_length` | not stated | [page](https://docs.mistral.ai/openapi.yaml) |
| models.dev | registry | `GET https://models.dev/api.json` | `{provider}.models.{model_id}.limit.context` | not stated | [page](https://raw.githubusercontent.com/anomalyco/models.dev/dev/README.md) |
| Moonshot AI (Kimi) | vendor | `GET /v1/models` | `data[].context_length` | not stated | [page](https://platform.kimi.ai/docs/api/list-models.md) |
| Morph | vendor | `GET https://www.morphllm.com/api/models/json?prices=list (auth none)` | `data[].input_modalities[].supported_inputs.max_context_length.value (unit token)` | not stated | [page](https://www.morphllm.com/api/models/json?prices=list) |
| Novita AI | vendor | `GET https://api.novita.ai/openai/v1/models` | `data[].context_size` | not stated | [page](https://docs.novita.ai/api-reference/model-apis-llm-list-models.md) |
| NVIDIA NIM (hosted API catalog and self-hosted NIM containers) | vendor | `GET https://integrate.api.nvidia.com/v1/models (hosted)` | `data[].context_window` | not stated | [page](https://integrate.api.nvidia.com/v1/models) |
| Ollama | runner | `POST /api/show` | `model_info["<architecture>.context_length"]` | trained (the GGUF context_length key); the served value is num_ctx, a different field | [page](https://raw.githubusercontent.com/ollama/ollama/41f5fe100f885aee7cf57b4b88292525d1e1739a/docs/api.md) |
| OpenRouter | gateway | `GET /api/v1/models` | `data[].context_length` | the model's maximum (the sentence does not say whether output is counted) | [page](https://openrouter.ai/docs/guides/overview/models.md) |
| Reka | vendor | `GET /v1/models` | `data[].context_length` | total | [page](https://docs.reka.ai/chat/api-reference/list-models.md) |
| SambaNova Cloud (SambaCloud) | vendor | `GET https://api.sambanova.ai/v1/models` | `data[].context_length` | not stated | [page](https://docs.sambanova.ai/docs/api-reference/models/get-environments-available-model-list-metadata.md) |
| SGLang | runner | `GET /v1/models` | `data[].max_model_len` | not stated | [page](https://raw.githubusercontent.com/sgl-project/sglang/9fa8c2b64d9ff9742bc8b9eb82b070f80a6eff8a/python/sglang/srt/entrypoints/openai/protocol.py) |
| Text Generation Inference (TGI) | runner | `GET /info` | `max_total_tokens` | total (prompt plus new tokens); a launch setting | [page](https://raw.githubusercontent.com/huggingface/text-generation-inference/b4adbf2f6e2e721280bd0ea5f91d70f7d033f5ed/docs/openapi.json) |
| Thinking Machines Lab Tinker | vendor | `GET https://tinker-docs.thinkingmachines.ai/tinker/models.json` | `[].context` | not stated | [page](https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/index.md) |
| Together AI | vendor | `GET https://api.together.xyz/v1/models` | `[].context_length` | not stated | [page](https://together-ai-preview.mintlify.app/api-reference/models/list-all-models.md) |
| vLLM | runner | `GET /v1/models` | `data[].max_model_len` | total (prompt and output); the value the server was started with | [page](https://raw.githubusercontent.com/vllm-project/vllm/f24e97640356ba19c74d9f6ffb838268d61c1333/vllm/entrypoints/serve/engine/protocol.py) |
| ByteDance Volcengine Ark (火山方舟) Models API | vendor | `GET https://ark.cn-beijing.volces.com/api/v3/models` | `data[].token_limits.context_window` | not stated | [page](https://docs.volcengine.com/docs/zh/ark/models-api.md) |
| xAI (Grok API) | vendor | `GET /v1/models` | `data[].context_length` | not stated | [page](https://docs.grok.com/developers/rest-api-reference/inference/models.md) |

## Meanings checked in the source code

The vendor page does not say what these numbers count, so the code or the project's own docs were read:

- vllm: vllm/config/model.py:283-284 at f24e9764: "Model context length (prompt and output). If unspecified, will be automatically derived from the model config."
- tgi: launcher/src/main.rs:685-693 at b4adbf2f: a prompt of 1000 plus 512 new tokens, or a prompt of 1 plus 1511, for a value of 1512
- sglang: python/sglang/srt/entrypoints/http_server.py:2135 at 9fa8c2b6; no sentence says what it counts
- ollama: GGUF spec defines the architecture's context_length as the length the model was trained on; ollama's docs/api.md shows the key but does not define it
- lmstudio: lmstudio-ai/docs 1_developer/2_rest/list.md: "Maximum context length supported by the model"
- llamacpp: the field name n_ctx_train; tools/server/README.md shows it and does not list meta.n_ctx, which the code emits
- openrouter: records/sources/openrouter.json quote: "Maximum context window size in tokens"; no sentence on the page says prompt plus output, so the earlier label total is withdrawn

## Documented in prose only (no field in any response)

- AI21 Labs ([page](https://docs.ai21.com/docs/jamba-foundation-models.md))
- Databricks Foundation Model APIs (Model Serving) ([page](https://docs.databricks.com/api/model-serving/v1/list-inference-endpoints.md))
- Liquid AI ([page](https://docs.liquid.ai/api/models.md))

## Listing carries no context window

- Amazon Bedrock ([page](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_FoundationModelSummary.html))
- Meta Model API (llama.developer.meta.com now redirects to dev.meta.ai) ([page](https://dev.meta.ai/docs/api-reference/models/list-models.md))
- MiniMax ([page](https://platform.minimax.io/docs/api-reference/models/openai/list-models.md))
- OpenAI ([page](https://developers.openai.com/api/reference/resources/models/methods/list.md))
- Perplexity API (Agent API + Orchestrator API) ([page](https://docs.perplexity.ai/docs/orchestrator/models.md))
- Xiaomi MiMo API Open Platform ([page](https://mimo.mi.com/docs/en-US/api/model/list-models-get.md))

## Not found

- Zhipu AI (Z.ai / BigModel) (every page and spec we could reach returned 401 or listed no such field)

## Counts

- Sources read: 48
- Numeric context field in a response or registry file: 38
- Documented in prose only: 3
- None published: 6
- Not found: 1

What the number counts, among the sources with a numeric field:

-  20  not stated
-   8  prompt plus output (total)
-   3  the window being served
-   3  prompt only (input)
-   2  the trained maximum, not what is served
-   2  the model maximum (not stated as trained or loaded)

Names of the numeric field, by number of sources:

-  13  `context_length`
-   5  `max_context_length`
-   5  `context_window`
-   2  `max_model_len`
-   2  `max_input_tokens`
-   2  `context`
-   1  `value`
-   1  `n_ctx_train`
-   1  `max_total_tokens`
-   1  `max_sequence_length`
-   1  `max_context_size`
-   1  `maxContextToken`
-   1  `inputTokenLimit`
-   1  `context_size`
-   1  `contextLength`
