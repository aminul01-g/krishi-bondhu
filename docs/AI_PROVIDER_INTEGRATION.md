# AI Provider Integration

Multi-provider support is implemented as `httpx` adapters behind one protocol
(`backend/app/providers/`) — no per-provider SDKs (the previous env-based
provider module imported SDKs that were not installed).

## Adapter protocol (`base.py`)

- `chat(messages, model, temperature?, max_tokens?) -> ChatResult{text, model, token_usage|null, latency_ms}`
- `embed(texts, model) -> EmbeddingResult{vectors, dim, token_usage|null, latency_ms}`
- `list_models() -> [DiscoveredModel{model_id, display_name, capabilities}]`
- `rerank(query, texts, model) -> scores` (default: capability error)
- `test_connection()` — discovery when supported; otherwise an honest
  “not fully verified” result (never a fake success).

Errors: `ProviderError` (sanitized message; keys never included),
`AdapterCapabilityError` for unsupported operations.

## Presets (`factory.py` → `PROVIDER_PRESETS`)

| `provider_type` | Adapter | Default base URL | Key required | Discovery | Embeddings |
|---|---|---|---|---|---|
| `openai` | OpenAI-compatible | `https://api.openai.com/v1` | yes | yes | yes |
| `openrouter` | OpenAI-compatible | `https://openrouter.ai/api/v1` | yes | yes | yes* |
| `groq` | OpenAI-compatible | `https://api.groq.com/openai/v1` | yes | yes | model-dependent |
| `ollama` | OpenAI-compatible | `http://localhost:11434/v1` | no | yes | yes (when model supports) |
| `vllm` | OpenAI-compatible | `http://localhost:8000/v1` | no | yes | yes (when model supports) |
| `custom` / `openai_compatible` | OpenAI-compatible | *(required)* | optional | yes (if `/models` exists) | yes |
| `gemini` | Native REST | `generativelanguage.googleapis.com/v1beta` | yes | yes (`chat`/`embedding` caps inferred) | yes (batchEmbedContents) |
| `anthropic` | Native Messages API | `api.anthropic.com/v1` | yes | yes | **no — explicit capability error** |
| `huggingface` | Router chat + feature-extraction | `router.huggingface.co/v1` | yes | no (manual model ids) | yes |
| `mock` | Deterministic test/demo | — | no | yes | hashing (64-dim, lexical) |
| `local` | sentence-transformers (existing service) | — | no | no | yes |

\* provider/model dependent; failures surface as sanitized provider errors.

Model *roles* (`chat`, `embedding`, `rerank`, `vision`, `audio`) and
capability flags are stored per `ModelConfiguration`; the UI is
capability-aware (e.g. Anthropic embedding models are rejected at creation,
vision role requires a vision-capable configuration path).

## Credentials

- Saved via Studio → encrypted with Fernet (`CREDENTIAL_ENCRYPTION_KEY`, or a
  key derived from `SECRET_KEY` for local dev) before storage.
- API responses expose only `has_api_key` and a last-4 hint.
- `PATCH /providers/{id}` with a new `api_key` rotates the credential and
  resets test status; rotations are audit-logged (without the secret).

## Verification status (honest)

- **Contract-tested** with `httpx.MockTransport` (no network): OpenAI-compatible
  chat/embed/discovery + error sanitization, Gemini chat/embed/discovery,
  Anthropic system separation + embedding-capability error, Mock determinism.
  See `backend/tests/test_provider_adapters.py`.
- **Not live-verified**: no real credentials were available in this
  environment, so no claim is made that a specific live model/endpoint works.
  To verify: connect a provider in the Studio, run *Test connection*, then a
  playground chat (traces show provider, measured latency, reported tokens).
- The deterministic **Mock** provider (chat `mock-chat`, embedding
  `mock-embed`) exercises the full journey offline and is labeled as such in
  the UI; `local` uses the pre-existing sentence-transformers service.

## Adding a provider

1. Implement the protocol in `backend/app/providers/<name>.py` (raise
   `AdapterCapabilityError` for unsupported ops; never log keys).
2. Register a preset in `factory.py` (`PROVIDER_PRESETS` + `_ADAPTER_CLASSES`).
3. Add MockTransport contract tests mirroring `test_provider_adapters.py`.

## Legacy env provider

The farmer path's env-configured LLM (`LLM_PROVIDER`, `GEMINI_API_KEY`, …)
remains available as the system fallback when no studio model is configured.
Studio provider connections are per-workspace and independent of env vars.
