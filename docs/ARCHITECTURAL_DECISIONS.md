# Architectural Decisions

ADR-style record of the decisions this reassessment is built on. Each entry states the context, the decision, its consequences and the alternatives that were considered. Status is `Accepted` for the target direction; `Partially implemented` where the working tree already contains part of it.

Line-level current-state evidence lives in `ARCHITECTURE_AUDIT.md`; the resulting design is in `TARGET_ARCHITECTURE_V2.md`.

---

## ADR-001: Modular monolith, no microservices

**Status:** Accepted · **Date:** 2026-12-07

**Context:** One FastAPI process, one React SPA, Postgres and a small worker serve a farmer app plus a Studio. The current deployment is single-node and the team is small. The audit found coupling *inside* the process, not a scaling bottleneck that services would solve.

**Decision:** Keep a modular monolith. One API deployable, one worker deployable, one database. Enforce internal module boundaries instead of network boundaries.

**Consequences:**
- Positive: one deploy, one transaction boundary, simple local development, no distributed tracing tax.
- Negative: the process carries all dependencies and all surfaces; a module boundary violation is a human mistake rather than a network error.
- Neutral: the worker is a separate process from the same image, which is process separation without a service split.

**Alternatives:** Microservices per surface (rejected: unjustified operational cost); a separate RAG service (rejected: the vector store is already Postgres); serverless functions (rejected: long-running ingestion and SSE do not fit).

---

## ADR-002: Enforced module boundaries and dependency direction

**Status:** Accepted · **Date:** 2026-12-07

**Context:** `api/endpoints/`, `services/`, `rag/`, `intelligence/`, `agents/` and `crews/` import across each other; circular imports are managed by function-level imports (`intelligence/orchestrator.py`, `services/evaluation_service.py`). The audit found no layered rule that a reviewer or CI could enforce.

**Decision:** Organise the backend as `core/`, `platform/`, `domain/`, `knowledge/`, `ai/`, `api/`, `workers/` with one allowed direction: `core → platform → {knowledge, domain} → ai → api`; `workers` may depend on all but `api`. No module imports `api`. Enforce with an import-linter contract in CI.

**Consequences:**
- Positive: cycles become build failures; each module is testable with its dependencies mocked; ownership is obvious.
- Negative: moving existing files is mechanical churn and will touch many imports; some "services" must be split across modules.
- Neutral: lazy imports are allowed only where a runtime plugin boundary is genuine, and must be documented.

**Alternatives:** Keep the current structure with documentation only (rejected: it has already drifted); a single `app/` package with no internal boundaries (rejected: the audit shows the cost).

---

## ADR-003: Separate worker entrypoint with leased jobs

**Status:** Accepted · **Date:** 2026-12-07

**Context:** `jobs/worker.py` runs as an asyncio task inside the API process (`main.py:496,502`). Claiming is atomic (conditional `UPDATE`, `worker.py:55-86`), but a job left `running` by a crash is never requeued, and there is no graceful drain or concurrency control.

**Decision:** Add `workers/main.py` as a separate process from the same image. Keep the database as the queue. Add a lease (`claimed_at`, `heartbeat_at`, `lease_expires_at`), a reaper that requeues expired jobs, bounded concurrency, idempotent handlers and graceful shutdown.

**Consequences:**
- Positive: API latency is isolated from ingestion; restarts recover; the worker can scale independently.
- Negative: one more process to deploy and monitor; handlers must be idempotent.
- Neutral: no broker is introduced (see ADR-014).

**Alternatives:** Keep the in-process worker (rejected: stuck jobs and shared event loop); add Celery/Redis (rejected: Redis is currently only a weather cache, and a broker adds operational surface for a low-throughput queue).

---

## ADR-004: One LLM path through provider adapters and a model registry

**Status:** Accepted · **Date:** 2026-12-07

**Context:** Three generations coexist: the legacy env provider (`llm/provider.py` via `services/llm.py`), CrewAI's LLM factory, and the workspace adapters in `providers/`. `call_llm` silently returns English canned prose on failure (`services/llm.py:87-118`). The orchestrator prefers workspace models but falls back to the legacy path (`orchestrator.py:185-193, 324-340`).

**Decision:** Every model call goes through `ai/providers` adapters. Models are registered rows with roles and capabilities. Env configuration may seed a system connection but must not create a second code path. Failures return a typed error or a labelled degraded response.

**Consequences:**
- Positive: one place for retries, timeouts, streaming, token accounting and capability checks; consistent provider behaviour across farmer and Studio.
- Negative: the legacy stacks must be deleted with a dated plan; some env-only deployments need a seeded connection.
- Neutral: adding a provider means implementing one protocol.

**Alternatives:** Keep the legacy path as a fallback (rejected: it hides failures and answers in the wrong language); adopt a third-party LLM gateway (rejected: extra dependency and data path).

---

## ADR-005: Declarative agent configs replace CrewAI personas

**Status:** Accepted · **Date:** 2026-12-07

**Context:** Sixteen CrewAI persona modules and five crew classes (`crews/krishi_crew.py:19-117`) form a tool-less second reasoning path next to the orchestrator. The platform already stores declarative agent rows (`agents` table, `serialize_agent`). CrewAI also broke the dependency lock once.

**Decision:** Remove CrewAI, the personas and the crews. Agents are declarative configurations (prompt, model, KBs, allowed tools, limits) executed by a small bounded runtime with explicit tools, max iterations, step logging and a stop condition.

**Consequences:**
- Positive: one reasoning model, evaluable and testable; a large dependency and a lockfile risk disappear; agents become data, editable in the Studio.
- Negative: the persona backstories must be mined for useful prompt content before deletion; the runtime must be built.
- Neutral: `allow_delegation` disappears; delegation becomes an explicit tool/step if ever needed.

**Alternatives:** Keep CrewAI only for the farmer path (rejected: maintains two behaviours and the lock risk); keep personas as prompt templates without CrewAI (possible interim, but the runtime is the target).

---

## ADR-006: Postgres-first retrieval behind the existing interface

**Status:** Accepted · **Date:** 2026-12-07

**Context:** `rag/retrieval.py` loads all chunks into Python, computes BM25 and cosine there, and filters metadata in Python. A pgvector column exists but is only mirrored (`rag/ingestion.py:49-79`); no `tsvector` exists. This is correct at demo scale and wrong at corpus scale.

**Decision:** Keep `retrieve_chunks(...) -> list[RetrievedChunk]` as the contract. In Postgres, rank with pgvector (`<=>`) and `tsvector`/`ts_rank` with SQL-side metadata filters; fuse with RRF. Keep the current Python implementation as the SQLite/test path. Validate with a retrieval benchmark before switching defaults.

**Consequences:**
- Positive: query cost scales with the index, not the corpus; one contract serves both implementations; ranking becomes measurable.
- Negative: SQL differs between dialects; the test corpus must include enough data to exercise filters; embedding dimension must be native (the 3072 pad should go).
- Neutral: SQLite tests still pass because they use the portable path.

**Alternatives:** Chroma/another vector DB (rejected: another store and no relational filters); keep Python ranking (rejected: linear scans at scale).

---

## ADR-007: Postgres is production truth, SQLite is a test adapter

**Status:** Accepted · **Date:** 2026-12-07

**Context:** SQLite bootstraps with `create_all`; Postgres uses Alembic (`main.py:285-317`). CI uses plain `postgres:15` without PostGIS/pgvector and does not run migrations. JSON columns hold filterable data. `user_id` typing is inconsistent.

**Decision:** Postgres + PostGIS + pgvector is the only supported production database. SQLite remains for fast unit tests. CI runs the real extension image, `alembic upgrade head` and a metadata drift check. Filterable fields become columns; JSON is reserved for opaque payloads and snapshots.

**Consequences:**
- Positive: pgvector/PostGIS paths are tested; migration drift is caught; queries can use columns.
- Negative: tests may need a Postgres service for integration suites; SQLite-only contributors need Docker.
- Neutral: Alembic stays the single schema authority.

**Alternatives:** SQLite everywhere (rejected: no pgvector/PostGIS, concurrency limits); Postgres only with no SQLite tests (slower unit tests, but acceptable if the suite demands it).

---

## ADR-008: Farmer-first five-loop product surface

**Status:** Accepted · **Date:** 2026-12-07 · **Partially implemented** (five-loop tab labels and removed routes are in the working tree)

**Context:** The farmer app had 17 routes behind five tabs; many features were reachable only through hub pages. Community, marketplace, traceability, sustainability and finance added surface area without a coherent loop. The product strategy audit found three audiences and one funnel.

**Decision:** The farmer surface is exactly five loops: **Ask, Today, My Farm, Market, Help/Expert**. Defer community, marketplace, traceability, sustainability and finance/credit. Removed routes redirect to the nearest surviving loop. "My Farm" gets a farm profile as its anchor; "Help" gets an expert request path.

**Consequences:**
- Positive: a coherent mobile product; every feature has a home; deferred work stops costing maintenance and trust.
- Negative: some existing functionality is hidden; users of removed pages need redirects and an explanation; market has no transaction step until marketplace returns.
- Neutral: backend routers for deferred features can remain quarantined behind flags, but must not appear in navigation.

**Alternatives:** Keep all features and improve discoverability (rejected: it preserves the incoherence); remove farmer app entirely and focus on Studio (rejected: the brand and the farmer value are the product).

---

## ADR-009: Studio as agricultural knowledge operations

**Status:** Accepted · **Date:** 2026-12-07

**Context:** The Studio grew to 17 sidebar links in 8 groups, mixing model infrastructure, RAG engineering, evaluation, observability and farmer-product links. It is a credible AI workbench but not an agricultural knowledge tool: knowledge review, provenance and feedback were not first-class destinations.

**Decision:** The Studio's primary object is a reviewed, attributed agricultural source. Primary destinations: Overview, Knowledge, Ask/Playground, Evaluate, Automate, Operate, Settings. Knowledge includes bases, documents, review queue, evaluation and farmer feedback. Models/providers/traces are infrastructure under Operate.

**Consequences:**
- Positive: curators have a queue of work; the product story is "agricultural knowledge operations", not a generic AI dashboard; the mobile nav can fit the primary set.
- Negative: existing pages must be regrouped and merged; some users lose familiar direct links.
- Neutral: the AI workbench capabilities remain, one level deeper.

**Alternatives:** Keep the developer-tool IA (rejected: it does not serve the organisational audience); split Studio into two products (rejected: shared auth, models, KBs and traces).

---

## ADR-010: Knowledge metadata and expert review lifecycle

**Status:** Accepted · **Date:** 2026-12-07 · **Partially implemented** (migration `0017_knowledge_spine` adds KB metadata, document review fields and the feedback table)

**Context:** Knowledge bases carried only name, description, tags and chunking config. Documents had no review state, so anything ingested was retrievable. Provenance was implicit.

**Decision:** Knowledge bases carry `crop_tags`, `region`, `season`, `source_authority` and `trust_level` (`community < expert < verified < official`). Documents follow `draft → in_review → published | rejected`; only published documents are retrievable; every transition is audited with reviewer and note. Trust level is shown beside citations and never silently upgraded.

**Consequences:**
- Positive: a bad source can be withdrawn without deleting history; farmers can see authority; filtering by crop/region/season becomes possible without re-ingestion.
- Negative: review is human work and will be a bottleneck; metadata must be maintained or it becomes decoration.
- Neutral: existing corpora default to `published`/`community` so nothing disappears on migration.

**Alternatives:** No review (rejected: unreviewed content reaches farmers); review at the chunk level (rejected: too granular for the workflow); trust derived automatically from source domain (rejected: unverifiable authority).

---

## ADR-011: Farmer feedback closes the knowledge loop

**Status:** Accepted · **Date:** 2026-12-07 · **Partially implemented** (`farmer_feedback` table, API and thumbs controls)

**Context:** Farmers could not rate an answer, so corpus errors had no product signal. The pipeline already knows the cited chunks, which is exactly what a curator needs to fix a source.

**Decision:** Store each rating with the exact query, answer, reason, comment and cited sources. The Studio exposes an open queue; resolving requires a note. Feedback is a signal for review, not a benchmark and not model training data without consent.

**Consequences:**
- Positive: real-world errors become actionable and traceable to a document; the farmer gets a voice.
- Negative: the queue needs triage ownership; bad data could bias curation if treated as truth.
- Neutral: no PII beyond the authenticated user id; retention is explicit.

**Alternatives:** No feedback (rejected: no correction signal); implicit analytics only (rejected: cannot recover the exact answer/source); auto-retraining on ratings (rejected: unvalidated and privacy-sensitive).

---

## ADR-012: Frontend tokens, primitives, one client, incremental TypeScript

**Status:** Accepted · **Date:** 2026-12-07 · **Partially implemented** (`components/ui/`, token palette, self-hosted fonts)

**Context:** React 18 JS without types; two API clients with duplicated headers that disagree on the default language (`api.js:33` vs `studioApi.js:26`); inline Tailwind strings; four test files and no page render tests; three styling systems.

**Decision:** Move all design values into tokens, build shared primitives, unify the API clients into one core with typed endpoint modules, and introduce TypeScript incrementally at the API boundary (`allowJs`, `checkJs`). Keep JSX pages as `.jsx` until touched.

**Consequences:**
- Positive: contract drift becomes a type error; one place for auth/language/workspace/401; visual consistency improves; tests can target primitives.
- Negative: a migration period with both JS and TS; the token migration touches every page.
- Neutral: no framework rewrite; React 18 stays.

**Alternatives:** Rewrite in TypeScript at once (rejected: too large, high regression risk); keep two clients (rejected: it already produced a language bug); adopt a component library (rejected: the product needs its own agricultural identity).

---

## ADR-013: "Field Almanac" design direction

**Status:** Accepted · **Date:** 2026-12-07

**Context:** The farmer app had a strong warm-green identity; the Studio had a generic slate/emerald SaaS look. The two halves felt stapled together. Decorative gradients and glass effects were present in the farmer CSS.

**Decision:** Adopt "Field Almanac": warm paper, deep green structure, turmeric as attention only, editorial Bengali-first typography with self-hosted Noto Sans Bengali, calm surfaces with no decorative gradients or glassmorphism. The Studio is a denser "lab notebook" variant of the same system, not a second brand.

**Consequences:**
- Positive: one identity across both surfaces; better Bengali readability; a distinctive, trustworthy product.
- Negative: less visual flash than a typical AI dashboard; the farmer-first type scale increases vertical space.
- Neutral: accessibility constraints (contrast, 48px targets) become part of the aesthetic, not an afterthought.

**Alternatives:** Keep the split identities (rejected: two products); adopt a generic modern SaaS look (rejected: interchangeable and not agricultural); full dark mode first (deferred: the current half-dark Studio is worse than none).

---

## ADR-014: Database-backed job queue instead of a broker

**Status:** Accepted · **Date:** 2026-12-07

**Context:** Jobs are low-volume (ingestion, evaluation, workflows) and already stored in `ingestion_jobs` with status, attempts, progress and a payload. Redis is present but used only by the weather cache.

**Decision:** Keep the database as the queue. Improve it with leases, a reaper, concurrency and idempotent handlers rather than adding Celery/RQ/Kafka.

**Consequences:**
- Positive: one source of truth, transactional with the data, testable without infrastructure, no broker to operate.
- Negative: polling adds latency and DB load; very high throughput would eventually need a broker.
- Neutral: the queue interface can later be backed by a broker without changing handlers.

**Alternatives:** Celery + Redis (rejected: operational surface for low volume); Kafka (rejected: grossly oversized); in-process only (rejected: stuck jobs, no isolation).

---

## ADR-015: In-DB traces before external observability

**Status:** Accepted · **Date:** 2026-12-07

**Context:** `AITrace`, audit logs and job rows already capture operations, stages, chunks, token usage and latency, and the Studio displays them. There is no metrics pipeline or OTel collector.

**Decision:** Keep product-visible traces in the database. Add structured logs with request IDs and a `/metrics` endpoint for RED metrics, LLM latency/errors, job depth and token spend. Introduce OTel only when there is a consumer (dashboards, alerting) and an export requirement.

**Consequences:**
- Positive: debuggability now, no collector to operate, traces remain queryable by the product.
- Negative: DB growth requires retention/purge; no distributed tracing across processes until OTel.
- Neutral: trace fields are already structured enough to export later.

**Alternatives:** OTel + Tempo/Jaeger now (rejected: infrastructure without a consumer); logs only (rejected: the product needs per-answer trace inspection).
