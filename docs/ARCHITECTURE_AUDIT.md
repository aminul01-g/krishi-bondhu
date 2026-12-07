# Architecture Audit

**Product:** Krishi Bondhu — FastAPI modular monolith + React 18/Vite SPA
**Date:** 2026-12-07
**Scope:** Backend composition, module boundaries, AI/RAG stack, jobs, data layer, frontend, security, observability, testing and deployment.
**Method:** Read the working tree (`backend/app/`, `frontend/src/`, CI, Docker). No code was modified. No runtime measurements were taken; all claims are source-verified.
**Prior work:** This is an independent reassessment. It complements, not replaces, `docs/independent-audit/ARCHITECTURE_AUDIT.md`.

> **Snapshot note:** the tree contained uncommitted reassessment work (knowledge-spine fields, feedback API, five-loop navigation, shared UI primitives). Line numbers describe the state read during this audit.

---

## 1. Verdict

The shape is right: **one FastAPI process, one Postgres, one React SPA** is the correct size for this product, and no microservice split is justified. The debt is inside the shape, not the shape itself: a 1,100-line composition root, three generations of LLM calling, a CrewAI persona layer that duplicates the real agent model, retrieval that is still Python-side despite a pgvector column, and a worker that lives inside the API process. These are fixable incrementally without a rewrite.

**Overall: sound foundation, high internal duplication, moderate operational risk.**

---

## 2. System inventory (observed)

- `backend/app/main.py` is **1,126 lines** and mounts **28 routers** (`main.py:349-378`), five startup hooks (`main.py:272,323,335,489`), a WebSocket endpoint (`main.py:588`), four inline farmer endpoints (`main.py:614,773,927,1111`), the SPA fallback (`main.py:1111`), rate limiting, CORS, security headers and global exception handlers.
- `backend/app/` contains at least these parallel stacks: `agents/` (16 CrewAI persona modules), `crews/` (5 crew classes), `llm/` (legacy provider), `providers/` (new adapters), `intelligence/` (orchestrator), `rag/`, `services/`, `jobs/`, `models/`, `api/endpoints/`.
- `backend/app/jobs/worker.py` is a DB-poll worker started as an in-process asyncio task (`main.py:496,502`).
- `docker-compose.yml` runs backend, frontend, Postgres (PostGIS + pgvector image) and Redis; there is **no worker service**.
- `frontend/src/App.jsx` routes **12 farmer pages** and **16 Studio pages**; `frontend/package.json` has no TypeScript dependency.
- CI (`.github/workflows/test.yml`) runs flake8, bandit/pip-audit (non-blocking), pytest against a **plain `postgres:15`** service, frontend lint/test/build, and Docker builds.

---

## 3. Findings

### F1. The composition root is still the coupling centre (High)

**Observed:** `main.py` owns app creation, middleware, exception handlers, five startup hooks, scheduler, two worker loops, WebSocket management, three chat/upload endpoints, TTS file serving and SPA serving. The chat logic is implemented three times in this file (`upload_audio` 614, `upload_image` 773, `chat` 927) and a fourth time in `api/endpoints/chat_stream.py` (which re-implements conversation saving locally, `chat_stream.py:103-120`). Greeting detection, language detection, orchestrator fallback, TTS and memory extraction are copy-pasted per endpoint.

**Why it matters:** every change to the core chat contract must be made in four places; drift is already visible (different metadata handling, different fallbacks, different TTS rules).

**Recommendation:** introduce an application factory (`create_app()`), move endpoints into thin routers, and extract one `FarmerAskService` that all entry points call. Delete duplicated helpers. Do this one endpoint per PR with existing tests as guardrails; no big-bang rewrite.

### F2. No enforced module boundaries (High)

**Observed:** `api/endpoints/` call services, RAG and models directly. `intelligence/orchestrator.py` imports `rag.retrieval`, `rag.resolver`, `services.agricultural_safety`, `models.platform_models` and `core.platform_deps` inside function bodies (lazy imports to break cycles). `services/evaluation_service.py` imports playground execution; `workflow_service.py` imports ingestion and playground. The dependency graph is held together by convention and deferred imports.

**Why it matters:** circular imports are suppressed rather than designed away; a change in a service can break an unrelated router at import time; tests cannot isolate a domain.

**Recommendation:** adopt explicit modules with an allowed-dependency direction (see `TARGET_ARCHITECTURE_V2.md`): `core ← domain/knowledge/ai/platform ← api`, and workers depend on modules, never the reverse. Enforce with an import-linter rule in CI.

### F3. Three LLM generations coexist (High)

**Observed:**
1. Legacy env provider through `services/llm.call_llm` (`services/llm.py:87-95`), backed by `llm/provider.py` (441 lines).
2. CrewAI agents with their own LLM factory (`config/agent_llm.py`, `agents/*.py`).
3. Workspace provider adapters in `providers/`, used by Studio and preferred by the orchestrator (`orchestrator.py:185-193`).

`call_llm` swallows every failure and returns a keyword-matched **English canned answer** (`services/llm.py:97-118`). The orchestrator falls back from the workspace adapter to this path (`orchestrator.py:324-340`). A farmer can receive boilerplate that looks like an answer, with no error and no trace.

**Why it matters:** unpredictable answer quality, language mismatch, no observability, and three dependency surfaces to maintain.

**Recommendation:** one path through `ai/` provider adapters. Keep the legacy env connection as a seeded "system provider" if needed, then delete the old stacks with a dated removal. On failure, return a typed degraded response that the UI can label ("AI unavailable — showing basic guidance"), never silent canned prose.

### F4. Two competing agent models (High)

**Observed:** the CrewAI layer defines 16 personas (`agents/*.py`, 13–18 lines each) and five crews (`crews/krishi_crew.py:19-117`) with `Process.sequential` and `verbose=True`. The README itself notes the personas do not call the service layer through bound tools (`README.md:103-106`). Meanwhile the platform already stores declarative agent configs (name, prompt, model, KBs, tool names) in the `agents` table (`models/platform_models.py`, `serialize_agent` in `platform_common.py:155-163`).

**Why it matters:** the persona path is a second, untested, tool-less explanation layer; it can answer differently from the real orchestrator and is hard to evaluate.

**Recommendation:** remove the CrewAI personas and crews. Keep declarative agent configs and build a small runtime in `ai/agent_runtime` with explicit tools, max iterations, step logging and termination conditions. Migrate any unique persona prompt text into templates that are versioned.

### F5. Retrieval is still Python-side over the whole corpus (High)

**Observed:** `rag/retrieval.py` loads every chunk for the selected knowledge bases into memory (`_load_chunks`), tokenizes all of them for BM25 (`bm25_scores`, lines 45-72), and computes cosine in Python (lines 34-42). The module docstring states this explicitly and notes pgvector search is not used (lines 10-12). Metadata filtering is a Python list comprehension over JSON (lines 122-127). `tsvector` appears nowhere in `backend/app`.

**Why it matters:** query cost grows linearly with corpus size and memory; at 10⁵ chunks a single farmer question can load a large corpus. It also makes ranking untestable at realistic scale.

**Recommendation:** keep the `retrieve_chunks` contract, push dense ranking to `pgvector` SQL (`ORDER BY embedding_vector <=> :q LIMIT k`) and lexical ranking to `tsvector`/`ts_rank`, apply metadata filters in SQL, and keep the current Python implementation as the SQLite/test path. Add a CI retrieval benchmark so the switch is measured, not assumed.

### F6. Ingestion writes vectors inefficiently (Medium)

**Observed:** `rag/ingestion.py:49-79` mirrors embeddings with one raw `UPDATE` per chunk inside a loop, casting to `vector(3072)` and zero-padding every embedding to 3072 dimensions (line 70). Chunks are also inserted row-by-row through the ORM (lines 199-223).

**Why it matters:** a 768-d embedding is stored as a 3,072-d vector, so the index and scan cost are roughly 4× what they need to be (cosine itself is unchanged by zero padding, but storage and index build time are not). Per-row updates make ingestion O(chunks) round trips.

**Recommendation:** one bulk insert/update, native dimension per embedding model (cap, don't pad), and a single transaction per document. Measure ingestion time before/after.

### F7. Worker has no lease and no separate entrypoint (Medium-High)

**Observed:** `jobs/worker.py` claims jobs with a conditional `UPDATE` (lines 55-86) and processes one job at a time. It runs as an asyncio task in the API process (`main.py:496,502`). There is no heartbeat or lease expiry: if the process dies mid-job, the row stays `running` forever. No graceful drain on shutdown.

**Why it matters:** restarts can strand ingestion/evaluation jobs; API latency and background work compete for the same event loop and memory; horizontal scaling would duplicate the scheduler and worker.

**Recommendation:** `workers/main.py` as a separate entrypoint, `claimed_at`/`heartbeat_at`/lease expiry with requeue, bounded concurrency, idempotent job handlers, and a graceful shutdown that releases claims. Keep the DB as the queue (ADR-013).

### F8. Data-layer divergence (Medium-High)

**Observed:** SQLite uses `create_all`; Postgres uses Alembic (`main.py:285-317`). CI runs against plain `postgres:15` without PostGIS/pgvector, while startup tries to create both extensions (`main.py:303-305`) and swallows failure. JSON columns hold chunk metadata, KB chunking config, agent tool lists and RAG settings. `user_id` is an integer FK in some tables and an `external_id` string in others (conversations, irrigation logs). CI does not run `alembic upgrade head`.

**Why it matters:** "works on SQLite" does not prove "works on Postgres"; pgvector/PostGIS code paths are effectively untested; JSON configs cannot be queried or validated by the database.

**Recommendation:** Postgres is the production truth and SQLite is a test adapter only (ADR-012). Use the PostGIS+pgvector image in CI, run `alembic upgrade head` plus a drift check, and promote first-class fields (crop/region/season/authority/review) out of JSON as the knowledge spine has started doing.

### F9. Frontend architecture is untyped and duplicated (Medium)

**Observed:** React 18 JS only (`frontend/package.json` has no TypeScript), two API clients with duplicated header/error/401 logic (`services/api.js:28-72`, `services/studioApi.js:20-73`) that disagree on the default language (`'bn'` vs `'en'`), inline Tailwind strings across pages, and **four test files** (`api.test.js`, `studioApi.test.js`, `seasonalAdvisory.test.js`, `studio/ui.test.js`) with no page render tests.

**Why it matters:** API contract drift is invisible until runtime; the language disagreement is a real bug class; the UI has no regression net beyond lint/build.

**Recommendation:** one `apiClient` core with auth, language, workspace and error handling; shared primitives (already started in `components/ui/`); incremental TypeScript starting with API types and the client; Playwright smoke tests for the five farmer loops and the Studio ingestion journey.

### F10. Security posture is solid in depth, weak at the edges (Medium)

**Observed strengths:** Fernet-encrypted provider credentials, never returned (`core/crypto.py`, `serialize_provider`), SSRF-guarded URL ingestion (`rag/url_fetch.py`), path containment for uploads and TTS (`rag/storage.py`, `main.py` TTS handler), JWT + bcrypt, rate limiting, workspace checks that hide existence with 404.

**Observed weaknesses:** CSP allows `'unsafe-inline'` and `'unsafe-eval'` (`main.py:154`); the middleware rewrites every cookie to `SameSite=None; Secure; Partitioned` (`main.py:170-178`), which weakens CSRF posture for a same-site app and exists to satisfy a Hugging Face iframe deployment; 24-hour access tokens with no refresh or revocation list (`core/security.py:43`); no API tokens for programmatic access; coarse workspace roles (owner/editor/viewer).

**Recommendation:** set CSP per environment without `unsafe-eval` in production; stop rewriting cookies globally (make the HF iframe mode explicit config); add short-lived access + refresh tokens; add scoped API tokens; move hosting-specific quirks out of core middleware.

### F11. Observability is good in-DB, absent at the system level (Medium)

**Observed:** `AITrace` rows capture operations, stages, retrieved chunks, token usage and latency; farmer chat traces are written when a workspace model serves (`orchestrator.py`); audit logs and job rows exist. There are no metrics, no OpenTelemetry, and logging falls back to stdlib when `structlog` is absent (`main.py:75-78`).

**Why it matters:** you can debug one answer, but you cannot see error rates, p95 latency, queue depth or token spend over time.

**Recommendation:** keep in-DB traces as the product-visible record. Add a `/metrics` endpoint (RED metrics, job depth, LLM latency/errors) and structured JSON logs with request IDs before adding any collector. Export traces to OTel only when a consumer exists.

### F12. CI gates are advisory (Medium)

**Observed:** style lint is `--exit-zero` (`test.yml:24-26`), bandit and pip-audit end with `|| true` (39-44), frontend lint is `|| true` (123), npm audit is `|| true` (135). The Postgres service is plain `postgres:15` (49-61), so extension-dependent code cannot run. The CI comment says coverage floor 15% while `pyproject.toml` sets `fail_under = 10` (line 103).

**Recommendation:** make correctness/security gates blocking, use the project's Postgres image with extensions, run migrations in CI, and reconcile the coverage floor in one place.

### F13. Deployment has two topologies and a heavy image (Medium)

**Observed:** `docker-compose.yml` runs an nginx frontend and a backend, but `main.py:1111` also serves the SPA. The backend image installs CrewAI, torch, transformers, chromadb, Prophet, sentence-transformers, OpenCV and more (`pyproject.toml:7-65`; `backend/Dockerfile` installs `requirements-heavy.txt` then the lock). Redis is used only by the weather cache (`services/weather_service.py:73-109`), not by jobs.

**Why it matters:** a large image slows deploys and widens the vulnerability surface; two static-serving paths create confusion; the API process carries ML training dependencies it never needs at request time.

**Recommendation:** split `requirements` into core API, ML inference and training extras; deploy worker and API from the same code but different commands; choose one static-serving topology and document it; drop Redis or use it for something the architecture depends on.

---

## 4. What holds up (preserve)

- **Modular monolith:** correct for the product and team size. Do not split into services.
- **Workspace-scoped multi-tenancy** with server-side role checks and 404-hiding.
- **Provider adapter protocol** with honest capability errors and sanitized provider messages.
- **Retrieval inspector and measured scores:** the Studio shows what was actually retrieved; mock embeddings are labelled as mock.
- **Deterministic agricultural services:** ET₀, irrigation optimizer, market adapters, safety guard. These are testable and honest about their data sources.
- **Provenance labels:** `simulated_data_used`, climate fallback labels, token/cost only when known.
- **In-DB traces and audit logs:** a good default before infrastructure.
- **The existing test suite's intent:** 142 test functions across 18 backend files, including platform journeys and provider contracts.

---

## 5. Architecture scorecard

| Area | Current | Target | Gap |
|---|---|---|---|
| Overall shape | Modular monolith | Same | None |
| Composition root | 1,126-line main.py | App factory + thin routers | Large |
| Module boundaries | Conventional, cyclic-suppressed | Enforced dependency rules | Large |
| LLM path | 3 generations | One adapter path | Large |
| Agent runtime | CrewAI personas + declarative rows | Declarative runtime only | Large |
| Retrieval | Python over JSON embeddings | pgvector + tsvector behind interface | Large |
| Jobs | In-process, no lease | Separate worker, leased jobs | Medium |
| Data layer | SQLite/Postgres divergence | Postgres truth, SQLite tests | Medium |
| Frontend | JS, 2 clients, few tests | Tokens, primitives, 1 client, TS boundary | Medium |
| Security | Good depth, weak edges | Environment-specific hardening | Medium |
| Observability | In-DB traces | Traces + metrics + structured logs | Medium |
| CI | Advisory gates | Blocking correctness/security gates | Medium |

---

## 6. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Chat logic drifts across four endpoints | High | High | Extract one service |
| Silent canned fallback answers a farmer | Medium | High | Typed degraded state, no silent fallback |
| Job stuck after restart | Medium | Medium | Lease + requeue |
| Retrieval collapses at corpus scale | Medium | High | SQL pushdown + benchmark |
| Postgres-only path breaks in prod | Medium | High | CI with real extensions + migrations |
| Unreviewed document reaches a farmer | Medium | High | Review status enforced in retrieval (now started) |
| Provider key or workspace leak | Low | Critical | Keep encryption + 404-hiding; add tests |
| CrewAI dependency breaks install again | Medium | Medium | Remove it |

---

## 7. Evidence gaps

- No load, latency or memory measurements were taken; scale claims are complexity arguments, not benchmarks.
- No Postgres-specific test run was performed for this audit.
- Mobile behaviour and accessibility were assessed from code, not devices or screen readers.
- Live LLM provider behaviour was not exercised; the existing audit's recorded evidence was used as context only.
