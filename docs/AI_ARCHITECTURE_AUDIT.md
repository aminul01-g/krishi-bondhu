# AI Architecture Audit

> Independent reassessment of Krishi Bondhu's AI/LLM architecture.
> Repository read at `backend/app/` (read-only). No code was modified for this audit.
>
> **Labels used throughout:** **[Verified]** = directly observed in source/evidence;
> **[Measured]** = a number from a saved baseline artifact (with its caveats);
> **[Estimate]** = reasoned projection, not measured; **[Recommendation]** = proposed,
> not implemented; **[Unknown]** = no evidence exists yet, with how to obtain it.

## 1. Executive summary

- Three LLM-calling stacks coexist today: the legacy environment-selected provider
  (`app/llm/provider.py`), the CrewAI persona layer (`app/crews/`, `app/agents/`), and
  the provider-adapter layer (`app/providers/`, resolved by `app/rag/resolver.py`).
  **[Verified]**
- Only the adapter layer is designed for per-workspace BYOK credentials, multi-provider
  configuration, capability honesty, and the Studio/RAG product. It is also the only
  stack with offline contract tests (`tests/test_provider_adapters.py`). **[Verified]**
- The farmer chat path already prefers a workspace adapter model and falls back to the
  legacy environment LLM (`IntelligenceOrchestrator._synthesize_with_workspace_llm` →
  `_synthesize`). Several feature endpoints still call CrewAI crews directly, and the
  voice/image endpoints keep a CrewAI fallback. **[Verified]**
- The established direction is one adapter path with CrewAI removed. This document
  assesses the current state and proposes a staged convergence that preserves the
  farmer experience while deleting the parallel stacks. **[Recommendation]**
- The adapter layer is clean but not yet production-resilient: no retries/backoff, no
  real streaming, no provider fallback chains, no structured-output enforcement, and
  reranking is implemented only by the Mock adapter. **[Verified]**

## 2. Current state: three LLM stacks

### 2.1 Stack A — legacy environment provider

- Entry point: `app/llm/provider.py`. Provider selection is environment-driven
  (`LLM_PROVIDER` or the first configured key among Groq, Hugging Face, Gemini, OpenAI,
  Anthropic, Cohere; otherwise a static `FallbackProvider`). See lines 29–109 and the
  factory at 378–397. **[Verified]**
- Each provider wraps a different vendor SDK (`google-generativeai`, `openai`,
  `anthropic`, `cohere`, `langchain-groq`, `langchain-huggingface`) behind one
  synchronous `generate_content(prompt, system_instruction)` method. **[Verified]**
- Consumers: `app/services/llm.py:87-95` (`call_llm`), `app/config/llm_factory.py`,
  `app/config/agent_llm.py` (the CrewAI bridge), and `app/services/memory.py:100`.
  **[Verified]**
- Characteristics: synchronous, no token-usage reporting, no per-workspace keys, no
  capability model, no tracing. It is a process-wide singleton. **[Verified]**

### 2.2 Stack B — CrewAI persona layer

- 16 persona classes in `app/agents/*.py`, grouped into five crews in
  `app/crews/krishi_crew.py:19-117` (`KrishiCrew`, market, health/soil, emergency,
  finance). Each persona obtains a CrewAI-compatible LLM from
  `app/config/agent_llm.py:351-385` (`CrewCompatibleLLM`, a subclass of CrewAI's
  `BaseLLM` wrapping Stack A). **[Verified]**
- The personas are LLM-only reasoning roles; the README states explicitly that they do
  not call the service layer through bound tools. Deterministic domain logic is reached
  through the feature endpoints instead. **[Verified]**
- Call sites include `main.py` chat/voice/image paths (fallback), `api/endpoints/water.py`,
  `market.py`, `finance.py`, `planner.py`, `diary.py`, `soil.py`, `sustainability.py`,
  `community.py`, `recommendations.py`, `emergency.py`, and `marketplace.py`.
  **[Verified]**
- Cost: a heavy `crewai>=1.0,<2` dependency, a second prompt/config surface, and a path
  that produces fluent text without the orchestrator's tool evidence, provenance flags,
  or safety guard. **[Verified]**

### 2.3 Stack C — provider-adapter layer

- `app/providers/` defines a small adapter protocol (`base.py`), six adapter classes
  (`openai_compatible`, `gemini`, `anthropic`, `huggingface`, `mock`, `local`) and
  twelve presets (`factory.py:19-32`). Adapters use `httpx` directly, declare
  capabilities, raise sanitized `ProviderError`s, and return token usage only when the
  provider reports it. **[Verified]**
- `app/rag/resolver.py:33-54` resolves a stored `ModelConfiguration` through its
  `ProviderConnection`, decrypting the API key in memory only. Keys are Fernet-encrypted
  at rest and never returned by the API (`test_platform_studio.py:245-291`).
  **[Verified]**
- Consumers: ingestion, retrieval embeddings, playground/evaluation/workflow execution,
  the Studio, and the farmer orchestrator's preferred synthesis path. **[Verified]**

### 2.4 How the stacks interleave

| User path | Retrieval | Generation | Fallback |
|---|---|---|---|
| Farmer chat (`/api/chat`, SSE) | Workspace KBs when `KB_RAG_ENABLED`, else the 14-doc intelligence corpus | Workspace chat adapter, else Stack A | Static "basic mode" text |
| Voice / image (`main.py`) | Same orchestrator | Workspace adapter, else Stack A | CrewAI crew |
| Feature endpoints (water, market, planner, …) | Service layer | Deterministic service result | CrewAI crew for explanation |
| Studio playground / evaluation / workflows | `app/rag` retrieval | Adapter only | Provider error surfaced in trace |

**[Verified]** for the paths inspected (`main.py:640-720`, `chat_stream.py`, the endpoint
grep for `KrishiCrew`, `playground_service.py`).

The practical consequence is three different answers to the same operational questions:
which model is used, where the key comes from, whether the output is traced, and whether
the agricultural safety guard runs. For example, `guard_advice` runs unconditionally in
the farmer orchestrator (`orchestrator.py:168`) and in the image path
(`main.py:868-869`), but in the studio playground it runs only when an Agent is used
(`playground_service.py:304-310`). **[Verified]**

## 3. The adapter layer assessed

### 3.1 Verified strengths

- No SDK sprawl: six adapter classes cover the twelve provider presets (OpenAI,
  OpenRouter, Groq, Ollama, vLLM, custom and generic OpenAI-compatible, Gemini,
  Anthropic, Hugging Face, Mock, Local). **[Verified]**
- Capability honesty: unsupported embedding/rerank requests raise
  `AdapterCapabilityError` with an actionable message; Anthropic embeddings are rejected
  at model creation. **[Verified]**
- Credential handling: per-workspace encrypted keys, rotation, no key echoed in errors
  (`test_provider_adapters.py:75-82`, `test_platform_studio.py:245-291`). **[Verified]**
- Token usage and cost are reported only when genuinely known; cost requires
  user-supplied pricing (`resolver.py:72-86`). **[Verified]**
- Offline contract tests with `httpx.MockTransport` verify request/response translation
  without network access (`test_provider_adapters.py`). **[Verified]**

### 3.2 Verified gaps

| Gap | Evidence | Consequence | Recommendation |
|---|---|---|---|
| No retries/backoff | Adapters make a single `httpx` call (`openai_compatible.py:47-69`); no retry logic in `app/providers/` | Transient 429/5xx become user-visible failures | Bounded retry on 429/5xx with jitter and `Retry-After`; never retry 4xx auth errors |
| Streaming not implemented | `supports_streaming = True` on OpenAI-compatible (`openai_compatible.py:32`) but no stream method exists; farmer SSE splits a finished answer (`chat_stream.py:237-239`) | "Streaming" is cosmetic; time-to-first-token equals full generation time | Implement adapter-level streaming; keep post-hoc chunking only as fallback |
| No provider fallback chain | Orchestrator falls back to Stack A, not to another adapter | Availability depends on one connection | Ordered fallback list per workspace/agent with an explicit trace of which provider served |
| No structured outputs | Chat payloads send only model/messages/temperature/max_tokens (`openai_compatible.py:51-55`) | JSON-shaped answers must be parsed defensively downstream | Add JSON-schema output support where the provider supports it; validate and retry on schema failure |
| Reranking only in Mock | `rerank` is defined in `base.py:84` and `mock.py:67` only | "Optional reranking" is plumbing without a real provider path | Implement a rerank adapter (or a local cross-encoder) and evaluate it before claiming a gain |
| Global timeout | Adapter timeout is 60 s per call (`base.py:68`) | Long generations or slow providers have one blunt limit | Per-operation timeouts (chat/embed/discovery) and a total request budget |
| No rate-limit accounting | 429 is surfaced as a `ProviderError` | No backpressure or queueing | Token-bucket per connection; surface remaining quota when the provider reports it |

All rows above are **[Verified]** in the cited code except the consequence/recommendation
columns, which are analysis. **[Recommendation]**

### 3.3 Capability-honesty nuances

- `supports_streaming = True` currently overstates the implementation. a capability flag
  should describe implemented behavior, not intent. **[Verified]** / **[Recommendation]**
- `supports_vision = True` on the OpenAI-compatible adapter is pass-through only: the
  adapter forwards image content parts if the model accepts them; it does not validate
  model support. **[Verified]**
- The adapter error path includes up to 300 characters of the provider response body
  (`openai_compatible.py:19-25`). Keys are not echoed, but provider bodies can contain
  request metadata; treat them as sensitive in logs. **[Verified]** / **[Recommendation]**

## 4. Target architecture: one adapter path

### 4.1 Principles

1. **One call path.** All LLM and embedding calls go through `app/providers` via
   `app/rag/resolver.py`. No module talks to a vendor SDK directly.
2. **One credential model.** The legacy environment keys become a seeded "system"
   `ProviderConnection` (env-backed, not displayed), so the farmer path and the Studio
   resolve models the same way.
3. **Agents are configuration, not Python classes.** Personas become Agent Studio
   records (prompt + model + KBs + real tools), executed by the orchestrator.
4. **Deterministic domain logic stays deterministic.** Tools call services; the LLM
   explains, it does not compute irrigation or prices.
5. **Every generation is traceable.** Provider, model, latency, token usage (when
   reported), retrieved chunks, and safety-guard actions are recorded.
6. **Delete, don't wrap.** After parity, remove the legacy stacks rather than keeping
   compatibility shims indefinitely.

### 4.2 Target shape

```
Farmer UI / Studio UI
        │
        ▼
IntelligenceOrchestrator ──► domain tools (weather, water, market, yield, diary)
        │                         └─ deterministic services
        ▼
RAG service (retrieval + trust policy + context builder)
        │
        ▼
Model resolver (workspace/system connection → adapter + model id)
        │
        ▼
Provider adapters (httpx): OpenAI-compatible, Gemini, Anthropic, HF, Local, Mock
        │
        └─ traces + token usage + safety guard
```

### 4.3 What happens to each stack

- **Stack A (legacy env provider):** keep only as a system-connection adapter behind
  the resolver during migration; delete the vendor-SDK classes afterward. The
  `FallbackProvider` static text becomes an explicit "no model configured" UI state.
  **[Recommendation]**
- **Stack B (CrewAI):** port the five crew prompts/task templates into Agent Studio
  templates and orchestrator intent routing; run both paths in shadow mode on a fixed
  Bengali query set; compare outputs; then delete `app/crews/` and `app/agents/` and the
  `crewai` dependency. **[Recommendation]**
- **Stack C (adapters):** remains and is hardened (retries, streaming, fallback,
  structured outputs, rerank, observability). **[Recommendation]**

### 4.4 Migration sequence

| Phase | Work | Exit criterion |
|---|---|---|
| 0 | Inventory every LLM call site; tag stack, prompt, guard coverage | A complete call-site table exists |
| 1 | Seed the system connection; route Stack A consumers through the resolver | Farmer chat and memory use the adapter path; no behavior change on a fixed query set |
| 2 | Port CrewAI prompts to Agent templates; orchestrator covers their intents | Shadow comparison on ≥50 Bengali/English queries; no safety regression |
| 3 | Add resilience: retries, streaming, fallback chain, structured outputs | Contract tests + failure-injection tests pass |
| 4 | Delete `app/crews`, `app/agents`, `app/config/agent_llm.py`, `app/llm/provider.py`; drop `crewai` | `grep` finds no vendor-SDK imports; full test suite passes |
| 5 | Trace coverage and evaluation gates | Every farmer generation has a trace and an evaluated baseline |

Phases 0–5 are **[Recommendation]**. The parity set size (≥50) is a proposed minimum,
not a measured threshold; adjust after power analysis on the chosen metrics.

### 4.5 Risks and mitigations

- **Behavior regression in Bengali answers** → shadow evaluation with the expert rubric
  in `AI_EVALUATION_STRATEGY.md`, plus a feature flag and rollback.
- **Hidden CrewAI behavior** (delegation, task chaining) → inventory before porting;
  replace delegation with explicit intent routing, not implicit multi-agent loops.
- **Provider outage during migration** → fallback chain plus the deterministic "basic
  mode" answer; never a silent hallucination.
- **Scope creep** → migration ends at parity plus the resilience list, not a redesign.

## 5. Decisions requested

1. Approve the system-connection concept for environment credentials.
2. Approve CrewAI removal after shadow parity (date TBD).
3. Choose the streaming scope: adapter-level streaming for Studio and farmer, or farmer
   only in the first iteration.
4. Choose whether structured outputs are required for Agent/Workflow responses in v1.

## 6. Acceptance criteria for "one adapter path"

- [ ] No module outside `app/providers/` imports a vendor LLM SDK. **[Verifiable by grep]**
- [ ] `crewai` is absent from dependencies and no `app/crews`/`app/agents` imports remain.
- [ ] Every LLM call resolves through `app/rag/resolver.py` and writes a trace.
- [ ] Retries, streaming, fallback, and structured-output behavior have contract tests.
- [ ] The parity evaluation shows no regression on the agreed metric set.
- [ ] The agricultural safety guard runs on every farmer-facing generation path.

## 7. What is unknown

- **[Unknown]** Real provider failure rates and retry efficacy. Measure with fault
  injection on the adapter (429/500/timeout) and report success rate and added latency.
- **[Unknown]** The quality delta between CrewAI answers and orchestrator answers.
  Measure with the expert rubric on a blinded paired set before deleting CrewAI.
- **[Unknown]** Streaming latency benefit. Measure time-to-first-token and total latency
  with and without adapter streaming.
