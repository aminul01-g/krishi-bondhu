# Architecture Audit

Format per decision: current → strengths → weaknesses/risks → recommendation.

## 1. Overall shape: modular monolith (keep)
One FastAPI process + React SPA + Postgres/SQLite + DB-poll worker is the right size.
Platform code added as new modules (`providers/`, `rag/`, `jobs/`, studio routers)
alongside legacy farmer code. **Risk:** `main.py` remains a 1,000+ line coupling centre
(startup hooks ×5, scheduler, WS, SPA fallback, inline chat endpoints). **Recommendation:**
extract chat/upload endpoints into routers incrementally (one PR per endpoint, tests as
guardrails); do not big-bang rewrite. No microservices — unjustified at this scale.

## 2. Frontend
- **Current:** React 18 JS (no TS), Vite, Tailwind, lazy routes, context auth, two API
  clients (`services/api.js` farmer, `services/studioApi.js` studio), no data-fetching lib,
  no design-system tokens beyond Tailwind classes repeated inline.
- **Strengths:** code-splitting works; farmer PWA offline story real; studio pages functional.
- **Weaknesses:** JS without types in an API-heavy app (contract drift invisible); duplicated
  fetch logic/stale-workspace class of bugs (fixed reactively, twice); inline class strings
  everywhere (button/card styles copy-pasted per page); accessibility basics uneven
  (icon-only buttons, label association inconsistent); no component tests for studio pages.
- **Recommendation:** keep JS short-term; unify the two API clients into one core with
  workspace header injection; extract shared form/table components from studio pages;
  add TS incrementally at the API boundary (`studioApi` first). Do not rewrite.

## 3. Backend domains & coupling
- **Current:** router-per-feature (good), but services import across layers
  (`evaluation_service` → playground `execute_chat`; `workflow_service` → ingestion +
  playground; orchestrator → rag retrieval + resolver). Circular-import risk is managed
  by lazy imports in several places.
- **Strengths:** platform routers are additive; farmer paths untouched by default.
- **Weaknesses:** `main.py` inline endpoints duplicate orchestrator logic (chat/chat-stream/
  upload paths each re-implement greeting/intent/TTS/memory). Three LLM stacks coexist.
- **Recommendation:** converge LLM calling on the provider-adapter layer (legacy env becomes
  one more “system connection”); move inline endpoints to routers; keep lazy imports only
  where cycles are structural, and document them.

## 4. AI/provider architecture
- **Current:** protocol + httpx adapters (OpenAI-compat covers 6 types; native Gemini/
  Anthropic/HF; Mock/Local). Per-workspace encrypted credentials.
- **Strengths:** no SDK sprawl; capability errors honest (Anthropic embeddings);
  sanitized errors; token usage only when reported.
- **Weaknesses:** no retries/backoff, no streaming in studio chat (farmers have SSE via a
  separate path), no provider fallback chains, no structured-output enforcement, per-call
  latency timeouts are adapter-global (60s). Gemini still uses the deprecated
  `google-generativeai` legacy path in the *farmer* stack (separate from the new adapter).
- **Recommendation:** add bounded retry (429/5xx) + streaming to the OpenAI-compat adapter;
  route farmer generation through adapters (done this audit for workspace models);
  delete-at-date the legacy stacks.

## 5. RAG architecture
- **Current:** parse → chunk (4 strategies) → embed (provider/local/mock) → JSON vectors
  (+pgvector mirror) → dense cosine / portable BM25 / RRF hybrid / keyword → optional
  rewrite/rerank → `[n]` context → LLM.
- **Strengths:** strategies are real algorithms, scores are measured, inspector shows truth;
  dimension/versioning rules enforced; SSRF-safe URL ingestion.
- **Weaknesses:** ranking is Python-side over canonical JSON (fine ≤ ~10⁴–10⁵ chunks,
  not a pgvector-scale design despite the column existing); chunk default 1000 chars makes
  short docs single-chunk (document-level retrieval in practice); BM25 in Python is
  O(corpus) per query; no parent-child, no context compression, no query classification;
  mock-hash embeddings in the demo baseline are lexical, not semantic (labeled as such).
- **Recommendation:** move dense ranking into pgvector SQL behind the same interface once a
  Postgres CI service exists; add BM25 via Postgres `tsvector` in the same step; keep the
  portable path as the SQLite/test fallback. Add a CI-evaluated golden dataset (see
  AI_RAG_QUALITY_AUDIT) before tuning anything.

## 6. Database & jobs
- **Current:** SQLAlchemy async; Alembic additive migrations (0015 metadata-driven);
  SQLite dev / Postgres prod; DB-poll worker with attempts/progress/idempotency.
- **Weaknesses:** `user_id` typing inconsistency inherited (int FK vs external_id strings);
  JSON columns used liberally (flexible but unqueryable); worker claim was racy (fixed with
  conditional UPDATE); no row-lock/lease expiry if a worker dies mid-job (job stuck running);
  `create_all` on SQLite vs Alembic on Postgres can drift silently.
- **Recommendation:** add job lease (`started_at` + requeue stale-running in worker loop);
  add a CI check that `alembic upgrade head` on Postgres == metadata (needs PG service);
  stop adding JSON-config columns where a table belongs (agents’ tool list is borderline OK).

## 7. Dependency health (material finding)
- Locked `crewai==0.28.8` **cannot import the app** (`crewai.llms` missing; code targets
  ≥1.x). `uv lock` was additionally unsatisfiable (`crewai-tools==0.1.6` vs current index).
- **This audit repaired it:** crewai `>=1.0,<2`, dropped unused `crewai-tools`, regenerated
  `uv.lock` + `requirements-lock.txt` (crewai 1.15.50). Full suite passes on 1.x.
  Lesson: pins need CI that *imports the app*, not just installs.

## 8. AuthN/AuthZ
- JWT + bcrypt solid; workspace checks server-side everywhere in studio (404-hiding).
- Weaknesses fixed this audit: token wiped on transient errors; stale workspace persistence.
- Remaining: no refresh tokens (24h access tokens), no password reset/email flows,
  workspace roles are coarse. Fine for homelab/self-host; not yet multi-tenant SaaS.

## 9. Observability
- Traces cover playground/eval/workflow; farmer chats were untraced (**fixed**: `farmer_chat`
  traces when workspace LLM serves). No metrics/tracing telemetry (OTel), logs are
  structlog-optional. Job/audit logs exist. Recommendation: keep in-DB traces; add export
  endpoint before adding infrastructure.
