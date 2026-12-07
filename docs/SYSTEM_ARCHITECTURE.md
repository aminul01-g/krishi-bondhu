# System Architecture — Krishi Bondhu Platform

Krishi Bondhu is now two experiences on one backend:

1. **Farmer experience** (`/app/*`) — Bengali-first PWA, unchanged routes/services.
2. **Studio** (`/studio/*`) — multi-provider AI/RAG engineering platform (workspaces, providers/models, knowledge bases, RAG playground, agents, evaluation, workflows, traces).

## Component map

```
React SPA (Vite PWA)
├─ /app/*    farmer pages (existing) ──────────────┐
└─ /studio/* StudioLayout + studio pages           │
        │  fetch + Bearer JWT + X-Workspace-Id     │
        ▼                                          ▼
FastAPI (backend/app/main.py)              IntelligenceOrchestrator
├─ farmer routers (unchanged)              ├─ farmer context assembly
└─ platform routers (additive)             ├─ tool registry (weather/market/…)
   ├─ workspaces, providers, knowledge     └─ KB_RAG_ENABLED → workspace KB retrieval
   ├─ rag (configs, retrieve, playground)       (legacy corpus fallback otherwise)
   ├─ agents, evaluations, workflows, traces
        │
        ├─ app/providers/   adapter protocol + OpenAI-compat/Gemini/Anthropic/HF/Mock/Local
        ├─ app/rag/         chunking · parsing · ingestion · retrieval · url_fetch · storage · resolver
        ├─ app/jobs/        DB-poll worker (ingest / evaluate / workflow)
        └─ app/services/    playground_service, evaluation_service, workflow_service
        │
PostgreSQL 15 (+PostGIS +pgvector) prod · SQLite dev/test (same services, JSON embeddings)
Uploads: UPLOAD_DIR/workspaces/<ws>/<doc>/<file> · Redis: existing cache/rate-limit support
```

## Key decisions

| Decision | Choice | Rationale |
|---|---|---|
| Tenancy | Workspace = isolation boundary; default workspace auto-created for legacy users; cross-tenant access returns 404 | No identity leakage; zero migration friction for existing farmers |
| Vectors | Canonical JSON embeddings (portable) + zero-padded `vector(3072)` mirror column on Postgres (migration `0015`) | One code path for SQLite tests + Postgres prod; true embedding dim preserved per chunk/KB; BM25 computed portably |
| Providers | `httpx` adapters behind one protocol; OpenAI-compatible covers OpenAI/OpenRouter/Groq/Ollama/vLLM/custom | No SDK sprawl (previous SDK imports were broken); Mock/Local adapters for offline/tests |
| Credentials | Fernet-encrypted at rest, write-only API, last-4 hint, rotation endpoint, audit log | Secrets never echoed or logged |
| Background jobs | Generalized DB-poll worker over `ingestion_jobs` (attempts, progress, idempotency keys) | Runs locally/tests with no broker; replaces mock task results |
| Frontend | Existing React/JS/Tailwind kept; new `/studio` route tree + layout; farmer UI untouched | Avoids a risky TS rewrite; studio complexity stays out of the farmer path |
| Farmer RAG | Legacy corpus seeded as system KB; orchestrator uses workspace retrieval only when `KB_RAG_ENABLED=true` | Safer rollout; legacy behavior remains the default |
| Workflows | Sequential topological executor over node types with real handlers only | No decorative/fake nodes |

## Request flow (playground chat)

1. Router resolves workspace (header `X-Workspace-Id` or default), enforces role (viewer+).
2. `playground_service.execute_chat`: resolve KBs → embedding model → (optional query rewrite) → retrieval (dense/BM25/hybrid/keyword, RRF fusion) → optional rerank → agent tools (real intelligence tools) → LLM call via provider adapter → agricultural safety guard for agents.
3. Writes `AITrace` (measured stage ms, retrieved chunk ids/scores, provider-reported tokens or null) and persists user+assistant `PlaygroundMessage`s with citations.

## Failure behaviour

- No chat model configured → failed trace + clear 502 directing to Providers.
- Provider errors are sanitized (no keys, truncated bodies) and recorded per-model in compare mode instead of failing the whole request.
- Ingestion failures record stage/error on job+document, retry up to `max_attempts`, then surface for manual retry.
