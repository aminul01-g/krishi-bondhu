# Project Audit — Krishi Bondhu (pre-transformation)

Audit date: 2026-12-07 · Branch: `mission/transformation` · Working tree clean at audit time.

## What existed

| Area | State |
|---|---|
| Frontend | React 18 + Vite 5 PWA (JavaScript), Tailwind, i18next (bn/en), offline IndexedDB queue, 17 farmer pages under `/app/*`, lazy routes in `frontend/src/App.jsx` |
| Backend | FastAPI + SQLAlchemy 2 async, ~19 routers, `backend/app/main.py` (~1,044 lines) hosts chat/image/audio endpoints, WebSocket agent status, APScheduler daily alerts, legacy poll task worker |
| Auth | bcrypt (72-byte-safe) + JWT, `SECRET_KEY` fail-closed in production (`app/core/security.py`, `app/core/config.py`), rate limiting (slowapi optional) |
| Database | Alembic 14 migrations, Postgres (prod) / SQLite (dev+tests) duality via `app/db.py`; `pgvector` dependency + migration `0007`; community posts already use `Vector(384)` |
| AI path (farmer) | `IntelligenceOrchestrator`: farmer context → corpus retrieval → domain tools → cited LLM synthesis + agricultural safety guard; CrewAI persona fallback |
| RAG (legacy) | Hardcoded bilingual corpus in `app/intelligence/knowledge_corpus.py`; in-memory cosine / keyword-overlap retrieval in `app/intelligence/retrieval.py`; env-only single LLM provider in `app/llm/provider.py` |
| Deterministic services | Irrigation optimizer (DP), Hargreaves–Samani water balance, 3-tier vision fallback, Prophet/seasonal market trends, RandomForest yield (synthetic training data), credit/carbon services |
| Tests | ~125 backend test functions (pytest, SQLite in-memory), Vitest frontend |
| Infra | `docker-compose.yml` (backend volumes-mount source, frontend nginx :8080, plain `postgres:15`, redis), Dockerfiles, HF Spaces deployment notes |

## Findings that shaped the transformation

1. **No tenancy.** No workspaces; `user_id` is an int FK in some tables and a frontend `external_id` string in others. Multi-provider/per-KB features require a workspace isolation boundary.
2. **Providers were env-only and partly broken.** `app/llm/provider.py` selects one provider from env; its OpenAI/Anthropic/Cohere branches import SDKs absent from `pyproject.toml`. No per-user credentials, encryption, or model registry existed.
3. **RAG was a fixed in-code corpus.** No upload, parsing, chunking config, persisted chunks, knowledge bases, or jobs. Chroma was an unused dependency.
4. **Background worker was a stub.** `app/services/task_worker.py` returned canned `chat_analysis` / `satellite_scan` results.
5. **`main.py` monolith.** Chat/image/audio business logic inline; extracting the platform additively (new routers) avoided destabilizing farmer paths.
6. **SQL interpolation risk.** `app/utils/vector_utils.py` interpolated table/column names into SQL text (legacy helper, not used by the new platform code; flagged, not silently reused).
7. **Compose/Postgres mismatch.** Plain `postgres:15` image cannot provide PostGIS/pgvector extensions required by migration `0007`.
8. **One-shot conversation model.** Legacy `conversations` rows store one transcript+reply JSON blob — unsuitable for multi-turn playground/agent chats, so the studio adds its own conversation/message tables without migrating farmer history.

## What was retained (intentionally)

- All farmer routes, pages, i18n, offline behavior, vision/irrigation/market/yield services, agricultural safety layer, and the intelligence orchestrator (now optionally backed by workspace KB retrieval behind `KB_RAG_ENABLED`).
- Auth/JWT/rate-limit/CORS hardening, Alembic history (new migration `0015` is additive), SQLite-dev/Postgres-prod duality.
- The curated corpus — seeded into a real *system knowledge base* (documents + chunks) instead of being deleted.

## Security risks found & addressed in the platform build

Default-secret rejection (pre-existing, kept) · no credential storage existed before (now encrypted, write-only) · SSRF surface created by URL ingestion (mitigated in `app/rag/url_fetch.py`) · path traversal in file serving (pre-existing TTS fix kept; document storage adds containment checks) · cross-workspace data access (workspace-scoped queries + 404-style hiding).

## Risks remaining / honest limits

- Live provider behaviour is verified only through `httpx.MockTransport` contract tests and the deterministic Mock adapter; real-API verification needs user credentials (see `AI_PROVIDER_INTEGRATION.md`).
- Postgres/pgvector integration is exercised by migration code but CI runs SQLite; the Docker image (PostGIS + pgvector) must be built to verify end-to-end (see `DEPLOYMENT_GUIDE.md`).
- Legacy `vector_utils.py` interpolation helper remains for old community code paths; new code does not use it.
- **Pre-existing dependency pin drift:** `crewai==0.28.8` is pinned in `pyproject.toml`/`requirements*.txt`/`uv.lock`, but `app/config/agent_llm.py` imports `crewai.llms.base_llm` (CrewAI ≥1.x API, per its own comments) and subclasses it. With the locked 0.28.8, `import app.main` fails before any platform code loads. This transformation did not change CrewAI pins (a 1.x migration needs its own compatibility pass over `app/agents/*`/`app/crews/*`); platform verification was therefore done in an env with CrewAI 1.x installed. Fix: bump the pin deliberately and re-run the agent-fallback tests.
