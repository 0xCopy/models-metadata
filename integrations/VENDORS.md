# Vendor inventory: who is covered, who is next

Starting point (not a criterion): the vendor prefixes on OpenRouter's live
`GET /api/v1/models` (471 models, fetched 2026-12-08). OpenRouter membership is
only where the list was read from; the target set is every model vendor that
publishes a spec or ships a client, on that list or not.

## Covered (example + issue/PR sent)

- Model vendors with a first-party client: OpenAI (Codex), Anthropic
  (Claude Code), Google (Gemini CLI) — `integrations/openai-codex/`,
  `integrations/claude-code/`, `integrations/gemini-cli/`.
- Nous Research (Hermes) — `integrations/hermes/`, NousResearch/hermes-agent#166146.
- Platform: OpenRouter — `integrations/openrouter/`.
- Client: Kilo Code — `integrations/kilo/`.
- Clients/registry: Cline, Roo Code, Continue, Goose, Zed, models.dev —
  `integrations/<slug>/` each (client checker + server fixture).
- Clients: OpenHands, Crush, SWE-agent, aichat, mods, mini-SWE-agent —
  `integrations/<slug>/` each (client checker + server fixture).
- Live-spec providers (verified serving + published spec, 2026-12-08): Mistral,
  Cohere, DeepSeek, xAI, Amazon Bedrock, Azure OpenAI, Moonshot/Kimi, Zhipu,
  MiniMax, Meta Model API, Alibaba DashScope/Qwen, NVIDIA NIM, IBM watsonx,
  Baidu Qianfan, Volcengine Ark, Tencent Hunyuan, Groq, Cerebras, Fireworks,
  Perplexity, Upstage, Writer, Together AI, DeepInfra, SambaNova,
  Xiaomi MiMo, StepFun, Liquid AI, Databricks, Novita, Baseten,
  Sakana AI, Arcee AI, Chutes, AI21 Labs, Aleph Alpha, Reka, TypeSafe,
  Morph, Prism Inference, Inference.net, Relace, Particle AI,
  Thinking Machines (Tinker) —
  `integrations/<slug>/` each (client checker + server fixture).
- Checked 2026-12-08 and excluded (no own serving API/spec found):
  RadixArk, Aion Labs, Cognitive Computations, InclusionAI, KT (model
  authors served by routers/self-hosting, or enterprise-only gateways).
  Remaining OpenRouter prefixes (elorian, gryphe, motif-technologies,
  perceptron, prism-ml, recursive, reflection, ricursiveai, sao10k,
  scaledown, thedrummer, tngtech, unbiased) are model/fine-tune accounts
  without a serving API found online.
- Earlier client/host examples: Pi, OpenCode, Aider (clients);
  kinfer, KoboldCpp, llama.cpp, Ollama, vLLM, LiteLLM (hosts).

## Remaining from the OpenRouter starting list (51 prefixes, no example yet)

aion-labs, amazon, baidu, bytedance, bytedance-seed, cognitivecomputations,
cohere, deepseek, elorian, fireworks, gryphe, ibm-granite, inclusionai,
inference-net, kt, liquid, meta, meta-llama, microsoft, minimax, mistralai,
moonshotai, morph, motif-technologies, nvidia, particle-ai, perceptron,
perplexity, prism-ml, qwen, radixark, recursive, reflection, rekaai, relace,
ricursiveai, sakana, sao10k, scaledown, stepfun, tencent, thedrummer,
thinkingmachines, tngtech, typesafe, unbiased, upstage, writer, x-ai, xiaomi,
z-ai.

## Not on the OpenRouter list (still targets when they publish a spec or ship a client)

Checked against models.dev's provider registry (which also lists many
resellers/routers that publish no spec of their own and are not targets):
arcee, cerebras, databricks, deepinfra, groq are registered there without an
OpenRouter vendor prefix under those names. Kilo Code (a client, not a model
vendor) was likewise off-list and is now covered above.
