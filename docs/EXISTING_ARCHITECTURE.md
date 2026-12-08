# Existing Architecture (as inspected, 2026-12-08)

## Topology

```
React/Vite PWA (frontend/)                FastAPI (backend/app/main.py)
 ├─ Farmer surface  /app/*                 ├─ /api/chat, /api/upload_audio, /api/upload_image (inline)
 │   dashboard chat market diary tips      ├─ chat_stream router (SSE)
 │   emergency soil water planner field    ├─ 18 feature routers (market, soil, water, finance, ...)
 │   profile                               └─ Studio routers (workspaces, providers, knowledge,
 ├─ Studio          /studio/*                   rag, agents, traces, evaluations, workflows, feedback)
 └─ api.js / studioApi.js (X-Workspace-Id)        │
                                                  ├─ IntelligenceOrchestrator → tools + retrieval + LLM
                                                  ├─ CrewAI personas (fallback conversational path)
                                                  ├─ Services: vision / weather / market / yield / ...
                                                  └─ Platform jobs worker (ingestion, eval, workflows)
PostgreSQL (PostGIS+pgvector) · Redis · SQLite fallback (dev/tests)
```

## Backend layers

| Layer | Location | Notes |
|---|---|---|
| Composition root | `backend/app/main.py` | Routers, middleware (CSP/auth cookies, rate-limit wiring, logging), startup seeds, scheduler, WebSocket manager, inline chat/image/audio endpoints. **1,128 lines — known debt.** |
| Config | `app/core/config.py`, `.env.example` | pydantic-settings; Fernet key from `CREDENTIAL_ENCRYPTION_KEY` or derived from `SECRET_KEY` (local only). |
| Auth | `app/core/dependencies.py`, `core/security.py` | JWT bearer; `get_current_user` loads DB user; WebSocket auth on handshake. |
| Workspace isolation | `app/core/platform_deps.py`, `api/endpoints/platform_common.py` (`resolve_workspace`) | Every Studio resource filters by `workspace_id`; `X-Workspace-Id` header, default-workspace fallback with stale-id self-heal on the client. |
| Farmer intelligence | `app/intelligence/` | `orchestrator.py`, `farmer_context.py`, `intent.py`, `tools.py`, `retrieval.py` (legacy corpus + keyword fallback), `knowledge_corpus.py` (14 seeded docs), `schemas.py` (`IntelligenceResult` now incl. `evidence_quality`), `evidence.py` (mission six). |
| Agents (legacy) | `app/agents/`, `app/crews/krishi_crew.py` | CrewAI 1.x personas; text-only (vision findings injected as text, `main.py` upload_image). |
| RAG platform | `app/rag/` | `parsing.py`, `chunking.py` (fixed/recursive/paragraph/sentence), `ingestion.py`, `retrieval.py` (dense/BM25/keyword/hybrid-RRF over canonical JSON embeddings; pgvector mirror on Postgres), `metrics.py`, `url_fetch.py` (SSRF-guarded), `resolver.py`. |
| Providers | `app/providers/` | Base adapter protocol (chat/embed/rerank/vision/audio capabilities, declared-not-assumed), OpenAI-compatible, Gemini, Anthropic, HuggingFace, Mock, local. Rerank executed in playground/retrieve paths when configured. |
| Domain services | `app/services/` | `vision_service.py` (+mission-six `image_quality.py`), `weather_service.py` (NASA POWER + BD climate fallback), `market_service.py` (Prophet/seasonal), `yield_service.py` (RF, synthetic-trained), `irrigation_optimizer.py`, `agricultural_safety.py`, `alert_service.py`, `knowledge_intelligence.py` (mission six), `evaluation_service.py`. |
| Jobs | `app/jobs/worker.py`, `services/task_worker.py` | DB-poll platform worker (ingestion/eval/workflow) with lease/retry; APScheduler daily alerts. |
| Persistence | `app/models/db_models.py`, `platform_models.py`, `alembic/versions/` | Farmer tables + additive platform tables; Alembic owns Postgres schema, `create_all` only for SQLite fallback (`main.py` startup). |

## Frontend layers

- **Farmer app:** `src/pages/` (Dashboard, Chat, Market, Diary, Tips, Emergency, Soil, Water, Planner, FieldHub, Profile*), `AppLayout`, Bengali i18n (`locales/`, `utils/i18n.js`), offline queue (`hooks/useOffline.js`, IndexedDB), SSE streaming chat (`services/api.js:streamChat`, citation/tool events) + non-streaming fallbacks.
- **Studio:** `src/pages/studio/` (Overview, Playground, Conversations, Providers, Models, KnowledgeBases(+Detail), DocumentsJobs, RagStudio, RetrievalExplorer, Evaluations, Feedback, **KnowledgeIntelligence (mission six)**, Agents, Workflows, Traces, Analytics, Settings), `StudioLayout` with workspace switcher, shared `ui.jsx` helpers.
- **Design system:** "Field Almanac" (warm paper, field green, turmeric), self-hosted Noto Sans Bengali + Inter, 44px targets — see `docs/DESIGN_SYSTEM_V2.md`.

## Data flow — farmer question (happy path)

1. `ChatPage` streams via SSE (`/api/chat/stream`) or posts `/api/chat`.
2. `IntelligenceOrchestrator.respond`: assemble context → retrieve (workspace KBs if `KB_RAG_ENABLED=true`, else legacy corpus) → intent tools → **evidence assessment (mission six)** → prompt (with abstention instruction when evidence is insufficient) → workspace chat model or env LLM → `guard_advice`.
3. Response carries `sources` (with trust/authority), `tool_traces`, `confidence` (now evidence-capped), `evidence_quality`; persisted as a `Conversation`; feedback can be submitted per answer.

## Data flow — document to answer (Studio)

Upload/URL/text → `Document`+`DocumentVersion`+`IngestionJob` → worker: parse → chunk (configurable) → embed (configured model; JSON canonical + pgvector mirror) → chunks persisted → retrieval (method/threshold/filters) → optional rerank → generation with `[n]` citations → `AITrace` row (stage timings, retrieved chunks, tokens where provider-reported).

## Deployment

`docker-compose.yml`: backend (volumes-mounted source for dev), frontend production build served by nginx proxying `/api`+WS, custom Postgres image (`docker/postgres`, PostGIS+pgvector), Redis. HF Spaces Docker variant also supported (README front-matter). No `.env` committed; `.env.example` is the schema.
