# Implementation Audit — What Actually Exists

Method: code inspection of every subsystem + live browser/API journeys (Groq live key,
Mock embeddings) on 2026-12-07. A feature counts as “implemented” only if its full
user journey was executed.

## Verdict by subsystem

| Subsystem | Status | Evidence / notes |
|---|---|---|
| Farmer app (PWA, bn/en, diary/market/soil/water/finance…) | **Implemented, aging** | Pages/routes work; deterministic services real. Dashboard crashed pre-audit (bad import, fixed). |
| Intelligence orchestrator (farmer chat) | **Partial → fixed** | Context+tools+citations+safety guard real. **Was env-LLM-only** (Studio Groq ignored — “provider not configured” to farmers). Now uses workspace default chat model with env fallback. |
| Auth (bcrypt/JWT) | Implemented, fragile session handling | Token cleared on any transient `getMe` failure (fixed: only 401/403). |
| Workspaces/RBAC (new) | Implemented | Default-workspace backfill-by-creation; foreign resources 404. Stale persisted workspace id broke Studio (fixed: validate + self-healing retry). |
| Provider adapters | Implemented | OpenAI-compat/Gemini/Anthropic/HF/Mock/Local over httpx. Live Groq verified (11 models). Whitespace-paste bug in base_url/key fixed server-side. Anthropic embeddings honestly unavailable. |
| Credential security | Implemented | Fernet at rest, write-only API, hints, rotation, audit. Dev fallback key derivation from `SECRET_KEY` documented. |
| Model management | Implemented | Roles/capabilities/defaults/pricing; “make default” action was missing in UI (added). |
| KB + ingestion | Implemented | Parse (PDF/DOCX/TXT/MD/CSV/XLSX/HTML/JSON)/chunk/embed/index async jobs with retries; verified live (mock embeddings). No auto-poll originally (added 3s polling). |
| Vector store | **Partial** | Canonical JSON embeddings + portable BM25; pgvector mirror column exists on Postgres but ranking is Python-side; Postgres path not integration-tested here (no Docker daemon). |
| Retrieval (dense/BM25/hybrid/keyword) | Implemented | Controlled baseline: dense/hybrid hit-rate 0.875, BM25/keyword 0.5 (mock-hash embeddings; see AI_RAG_QUALITY_AUDIT). |
| Reranking | Partial | Adapter protocol + Mock implementation; real rerank providers not wired — correctly reports “skipped/failed”, never fake scores. |
| Query rewriting | Implemented | Optional LLM rewrite with fallback; stage-reported. |
| Playground + compare | Implemented | Live Groq chat with citations/tokens/trace verified. Answers originally rendered raw markdown (fixed). |
| Agents | Partial | Configuration + templates + real tool allowlist executed via playground; vision tool not bound in playground (farmer vision path separate). |
| Tools (weather/market/yield…) | Implemented with honesty defects | NASA empty-data returned zeros as “live” (fixed → climate fallback labeled). Tool summaries leaked Python dict reprs (fixed formatting). Market/yield mark simulated data. |
| Evaluation | Partial | Exact retrieval metrics + labeled proxies real. No LLM-judge (by design — proxies are named proxies, not faithfulness). |
| Workflows | Partial | Sequential executor over 5 real node types; no canvas editor (structured builder instead). |
| Traces/analytics | Implemented (extended) | Playground/eval/workflow traced from the start; **farmer chats were untraced** (now traced when workspace LLM serves). |
| Background worker | Implemented (hardened) | DB-poll with retries/progress; original claim was race-prone under multi-worker (atomic claim added). Legacy `task_worker` still returns mock results for its own task types — dead-ish path, flagged. |
| Tests | Implemented | 144 backend + 9 frontend passing (1 pre-existing weather failure fixed). Postgres/crewai-pin env defects remain (see Architecture Audit). |
| Deployment | Partial | Compose definitions valid; Docker daemon unavailable in audit env so images unbuilt. PostGIS+pgvector image added. CrewAI lock pin was broken pre-audit (repaired to ≥1.x, lockfiles regenerated). |

## Duplicated / decorative / dead weight found

- **`app/utils/vector_utils.py`** — SQL-interpolating helper used by exactly one caller with hardcoded identifiers. Allowlisted now; candidate for deletion in favour of the RAG retrieval service.
- **Legacy env LLM stack is triple-implemented** (`app/llm/provider.py`, `app/services/llm.py`, `app/config/llm_factory.py`/`agent_llm.py`) with overlapping provider definitions and SDK imports not in dependencies. The Studio adapter layer is the better abstraction; legacy should shrink to a fallback shim.
- **CrewAI personas** — LLM-only agents that do not call tools (documented honestly in README, but still a parallel explanation universe next to the real tool registry).
- **Chroma dependency** — declared since before the platform, never used. Remove.
- **`main.py` (1,044+ lines)** — chat/upload endpoints inline; platform was added additively, but the file remains the coupling centre (startup hooks, scheduler, WS, SPA serving).
- **Two conversation models** (legacy one-shot `conversations`, playground multi-turn) — justified migration-wise, confusing product-wise (farmer history vs studio history live in different tables/screens).

## Feature-journey verification summary

Every headline journey was executed end-to-end at least once (browser or API):
register/login, provider connect+test+discover (live Groq), model CRUD/defaults,
KB create, text ingestion (async, polling now automatic), retrieval inspection,
live grounded chat with citations, traces deep-link, farmer Bengali chat,
evaluation run (hit-rate 1.0 on seeded doc), workflow execute, overview analytics.
Failure journeys verified: invalid provider key (sanitized 401), Anthropic-embedding
rejection, duplicate upload (409), corrupt/unsupported upload (400), SSRF URLs (blocked),
failed ingestion retry, cross-workspace 404s, unauthenticated 401s.
