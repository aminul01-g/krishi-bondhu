# Target Architecture V2

**Status:** Target design. Current-state evidence is in `ARCHITECTURE_AUDIT.md`; decisions are recorded in `ARCHITECTURAL_DECISIONS.md`.
**Constraint:** modular monolith. No microservices, no message broker, no service mesh. One deployable API, one deployable worker, one Postgres, one static frontend.

---

## 1. Goals and non-goals

**Goals**
1. One LLM path through provider adapters, one retrieval interface, one agent model.
2. Enforced module boundaries so the codebase stops relying on lazy imports.
3. A separate worker entrypoint with leased, idempotent jobs.
4. Postgres-first retrieval (pgvector + tsvector) behind the existing contract, with SQLite kept for tests.
5. A farmer-first product surface organised around five loops, and a Studio organised around knowledge operations.
6. A frontend with design tokens, shared primitives, one API client core and TypeScript at the API boundary.

**Non-goals**
- Microservices, event sourcing, CQRS, a separate vector database.
- Multi-region or active-active deployment.
- A general-purpose agent framework; only the agricultural assistant needs agents.
- Rewriting the farmer UI from scratch; the migration is incremental.

---

## 2. System context

```mermaid
graph TB
    subgraph Clients
        F[Farmer PWA<br/>React 18 · Bengali-first]
        S[Studio SPA<br/>React 18 · dense]
    end
    subgraph Deployables
        API[API process<br/>FastAPI]
        W[Worker process<br/>jobs · ingestion · evaluation]
    end
    subgraph Data
        PG[(PostgreSQL<br/>relational + pgvector + tsvector)]
        OBJ[(Object storage<br/>uploads · TTS)]
    end
    subgraph External
        LLM[LLM / embedding providers<br/>Groq · Gemini · OpenAI-compatible · local]
        WX[Weather API]
        MK[Market data]
        DAE[DAE / expert channel]
    end
    F --> API
    S --> API
    API --> PG
    API --> OBJ
    API --> LLM
    API --> WX
    API --> MK
    W --> PG
    W --> OBJ
    W --> LLM
    API -. escalation .-> DAE
```

Everything in the API box is one process. The worker is a second process from the same image and codebase. No client talks to Postgres or a provider directly.

---

## 3. Module layout

```
backend/app/
├── core/            cross-cutting, framework-free
├── platform/        identity, tenancy, persistence, jobs, storage, audit
├── domain/          farmer domain use cases and entities
│   └── farmer/
├── knowledge/       corpus, ingestion, retrieval, review, evaluation
├── ai/              providers, model registry, RAG orchestration, agents
├── api/             thin HTTP routers, grouped by surface
└── workers/         worker entrypoint and job handlers
```

### 3.1 `core/`
**Responsibility:** settings, logging, errors, security primitives, pure utilities, clock/IDs.
**Rules:** no imports from other app modules; no FastAPI request objects; no database access.
**Contains today:** `core/config.py`, `core/exceptions.py`, `core/logging.py`, `core/security.py`, `core/prompts.py` (prompts move to `ai/prompts`).
**Interface:** `settings`, exception types, `decode_access_token`, logging setup.

### 3.2 `platform/`
**Responsibility:** the non-agricultural substrate: users, workspaces and membership, database session/engine, job queue records, audit log, file storage, rate limiting, pagination and serializers.
**Owns tables:** `users`, `workspaces`, `workspace_members`, `ingestion_jobs` (queue record), `audit_logs`.
**Rules:** may import `core`; may not import `domain`, `knowledge`, `ai` or `api`. Job *records* live here; job *handlers* live in the owning module.
**Interface:** `get_db`, `get_current_user`, `resolve_workspace`, `enqueue_job`, `claim_job`, `write_audit`, `storage.put/get`.

### 3.3 `domain/farmer/`
**Responsibility:** what a farmer does, independent of HTTP and models: profile, plots, diary, planner, market queries, emergency reports, help/expert requests, feedback submission.
**Owns tables:** `farmer_profiles`, `conversations`, `diary_entries`, `irrigation_logs`, `alerts`, `emergency_reports`, `expert_requests`.
**Rules:** may import `platform`, and `ai`/`knowledge` **interfaces**; must not build prompts or run retrieval itself.
**Interface (use cases):** `AskQuestion`, `GetToday`, `ManageFarm`, `GetMarketAdvice`, `RequestHelp`, `SubmitFeedback`.

### 3.4 `knowledge/`
**Responsibility:** the agricultural corpus and its lifecycle: parsing, chunking, ingestion pipeline, retrieval queries, knowledge-base metadata, document versions, review workflow, evaluation datasets, feedback triage.
**Owns tables:** `knowledge_bases`, `documents`, `document_versions`, `document_chunks`, `evaluation_datasets`, `evaluation_items`, `evaluation_runs`, `farmer_feedback`.
**Rules:** may import `platform`; may not import `ai` or `api`. Returns plain data objects (`RetrievedChunk`), never prompts.
**Interface:**
- `ingest.document(...)`, `reindex.document(...)`
- `retrieval.retrieve(db, *, workspace_id, kb_ids, query, method, top_k, filters, query_embedding) -> list[RetrievedChunk]`
- `review.set_status(...)`, `feedback.list_open(...)`
- `evaluation.run(...)`

### 3.5 `ai/`
**Responsibility:** everything that talks to a model or composes model behaviour: provider adapters, model registry, RAG orchestration (prompt assembly, generation, citations), agent runtime, reranking, query rewriting, safety post-processing.
**Owns tables:** `provider_connections`, `model_configurations`, `rag_configurations`, `agents`, `ai_traces`, `workflows`, `workflow_executions`.
**Rules:** may import `platform`, `knowledge` (through its interface) and `core`; may not import `domain` or `api`.
**Interface:**
- `providers.get_adapter(type, api_key, base_url)`
- `registry.default_model(db, workspace_id, role)`
- `rag.answer(db, *, question, farmer_context, kb_ids, config) -> AiAnswer`
- `agents.run(config, input, tools) -> AgentResult`

### 3.6 `api/`
**Responsibility:** HTTP only: validation, auth dependencies, status codes, serialization, SSE framing.
**Rules:** may import all modules; no module may import `api`. Routers should be thin: one call to a use case, then serialize.
**Groups:** `api/auth/`, `api/farmer/` (ask, today, farm, market, help), `api/studio/` (knowledge, playground, evaluation, agents, providers, models, traces, analytics, settings, feedback), `api/health/`.

### 3.7 `workers/`
**Responsibility:** process entrypoint and job handlers.
**Rules:** imports `platform` for the queue and the owning module for the handler; never imports `api`.
**Interface:** `python -m workers.main` starts the loop; `HANDLERS: dict[job_type, callable]`.

### 3.8 Dependency direction

```mermaid
graph LR
    core --> platform
    platform --> knowledge
    platform --> domain
    knowledge --> ai
    domain --> ai
    ai --> api
    domain --> api
    knowledge --> api
    platform --> api
    platform --> workers
    knowledge --> workers
    ai --> workers
```

Formal rule: `core → platform → {knowledge, domain} → ai → api`, with `workers` allowed to depend on any module except `api`. Enforce with an import-linter contract in CI. There are no cycles.

---

## 4. Request flows

### 4.1 Farmer Ask (streaming)
1. `api/farmer/ask.py` authenticates, validates the multipart message/photo/voice, resolves language.
2. `domain/farmer.AskQuestion` loads profile, recent conversation and GPS.
3. It calls `ai/rag.answer(...)` with farmer context and the workspace KB set.
4. `ai/rag` embeds the query (if a model exists), calls `knowledge/retrieval.retrieve(...)`, classifies intent, runs tools, assembles the prompt, calls the adapter.
5. SSE events: `thinking → citation(s) → tool(s) → chunk(s) → done` (the existing contract in `chat_stream.py` is retained).
6. The domain saves the conversation and feedback handle; `ai` writes an `AITrace`.

**Failure contract:** if no model is available, return a typed `degraded` event with a deterministic, labelled advisory (never an unlabelled canned answer). If retrieval fails, answer without citations and say so.

### 4.2 Farmer photo diagnosis
Upload → save to storage → `ai/vision` runs the vision adapter → the text finding is passed to `ai/rag.answer` as evidence with an explicit uncertainty label → the safety guard post-processes. No agent persona sits between the model and the answer.

### 4.3 Knowledge ingestion
API upload → `knowledge.ingest.enqueue(...)` → worker claims job → parse → normalize → chunk → embed (through `ai/providers`) → bulk index (pgvector + tsvector) → mark document ready. Progress is written to the job row; the Studio polls or subscribes.

### 4.4 Retrieval
`knowledge/retrieval.py` exposes one function. Postgres implementation: SQL with `embedding_vector <=> :q` for dense, `search_vector @@ websearch_to_tsquery` + `ts_rank` for lexical, RRF fusion in SQL or a small Python merge of two ordered lists. SQLite implementation: the current Python path. Callers never know which is active.

### 4.5 Review and feedback
Farmer thumbs-down → `farmer_feedback` (open) → Studio queue → curator opens cited sources → fixes/rejects document → marks resolved. Rejected documents are excluded by retrieval at query time.

---

## 5. AI layer

```
ai/
├── providers/        base protocol · openai_compatible · gemini · anthropic · huggingface · local · mock
├── registry.py       default models by role, capability checks, pricing snapshots
├── rag/
│   ├── orchestration.py   question → context → prompt → generation → citations
│   ├── prompts.py         versioned templates (farmer, studio, evaluator)
│   ├── rerank.py          optional, only when configured
│   └── safety.py          agricultural guardrails
├── agents/
│   ├── config.py          declarative agent definitions (DB-backed)
│   └── runtime.py         bounded loop: plan → tool → observe → stop
└── traces.py
```

Rules:
- **One path to a model.** Every call goes through an adapter from `providers`. No direct SDK calls, no CrewAI, no second provider factory.
- **Registry, not env scattering.** Models are rows; env vars only seed a system connection.
- **Capabilities are declared and checked** (chat, embedding, rerank, vision, audio); an unsupported call fails with a clear message before the network request.
- **Token usage and cost are optional facts.** Report them only when the provider reports them or pricing is configured (the existing resolver already does this).
- **Agent runtime is bounded.** Max iterations, explicit tool allowlist, per-step trace, and a stop condition. Agents are configuration, not Python subclasses.
- **Prompts are code artifacts.** Versioned files, reviewed, with the model/config snapshot stored beside evaluation results.

---

## 6. Knowledge layer

### 6.1 Metadata model
`knowledge_bases`: name, description, `crop_tags`, `region`, `season`, `source_authority`, `trust_level`, embedding config, chunking config, archive state.
`documents`: title, source type/URL, checksum, version, status, `review_status`, reviewer, review note.
`document_chunks`: text, search text, embedding, dimension, model, token count, metadata.

Trust levels: `community < expert < verified < official`. They are set by curators and shown to farmers next to citations; never silently upgraded.

### 6.2 Review lifecycle
`draft → in_review → published | rejected`. Only `published` is retrievable. Rejection keeps history. Every transition is audited with actor and note.

### 6.3 Evaluation
Datasets contain queries with expected document/chunk IDs. Runs record the retrieval config snapshot, per-item retrieved IDs, measured metrics (hit rate, Recall@K, Precision@K, MRR) and latency. Deterministic proxies are labelled as proxies. No LLM-judge score is presented as ground truth.

### 6.4 Feedback loop
Feedback stores the exact query, answer, rating, reason, comment and cited sources. The Studio queue filters by rating/status. Resolution requires a note linking the corpus change.

---

## 7. Data architecture

- **Postgres is the production truth.** SQLite is a test adapter, not a deployment target (ADR-012).
- **pgvector** for dense search, **tsvector** generated column + GIN index for lexical search, both on `document_chunks`.
- **Migrations:** Alembic is the only schema authority in Postgres. CI runs `alembic upgrade head` and a metadata drift check against a real PostGIS+pgvector image.
- **JSON policy:** JSON is allowed for opaque provider payloads, trace stages and experiment snapshots. Anything filtered, sorted or joined is a column.
- **Tenancy:** every tenant-owned row carries `workspace_id`; access always goes through the workspace dependency. No raw `user_id`-only queries across tenants.
- **Retention:** traces and jobs have a configured retention window and a purge endpoint; feedback and review history are retained.

---

## 8. Workers

- Separate entrypoint: `python -m workers.main`.
- Job types: `ingest`, `reembed`, `evaluate`, `workflow`, `purge`.
- Claim: conditional `UPDATE ... WHERE status='pending' RETURNING id` (the existing atomic pattern is kept).
- Lease: `claimed_at`, `heartbeat_at`, `lease_expires_at`; a reaper requeues expired `running` jobs with an attempt increment.
- Idempotency: handlers must be safe to run twice; document re-processing replaces chunks atomically.
- Concurrency: configurable N; embedding calls bounded; graceful shutdown stops claiming and finishes or releases the current job.
- Observability: job depth, age, failure count exposed as metrics.

---

## 9. API design

- Thin routers grouped by surface; no business logic in `api/`.
- Response schemas are explicit Pydantic models; internal ORM objects are serialized through module serializers (never leak secrets).
- Errors: the existing envelope `{error, detail, code}` is kept; add a stable `code` per failure class, and a `degraded` flag for partial answers.
- SSE is the only streaming mechanism; event types are documented in one place (`api/farmer/ask.py`).
- Every mutating Studio endpoint requires editor/owner; reads require membership; unauthorized objects return 404.
- Pagination: `page`, `page_size`, `total`, `pages` (existing convention).

---

## 10. Frontend

```
frontend/src/
├── app/            routes, layouts, providers
├── ui/             tokens + primitives (Button, Field, Dialog, Table, Citation…)
├── features/       farmer/{today,ask,farm,market,help} · studio/{knowledge,playground,…}
├── services/       apiClient core + typed endpoint modules
├── hooks/
├── i18n/           bn.json · en.json
└── styles/         tokens.css · fonts.css
```

- **Design tokens** in CSS custom properties; Tailwind maps to them. No raw hex in pages.
- **One API client core:** base URL, auth token, language, workspace header, error normalization, 401 handling. Farmer and Studio are typed endpoint modules over it.
- **Incremental TypeScript:** start with `services/apiClient.ts`, response types and the Studio API; JSX pages may stay `.jsx` until touched. `allowJs` + `checkJs` at the boundary.
- **Data fetching:** one small hook (`useQuery`) instead of ad-hoc `useEffect` per page; abort signals and stale responses handled centrally.
- **Offline:** an explicit outbox only for actions that are safe to replay (diary, feedback), with visible queued/failed states. Do not claim seamless sync.
- **Testing:** Playwright for the five farmer loops and Studio ingestion; Vitest for primitives and client logic.

---

## 11. Security

- JWT short-lived access + refresh, revocation on logout; scoped API tokens for programmatic use.
- Credentials encrypted at rest (Fernet), never serialized, rotatable.
- Uploads: type/size allowlist, content sniffing, path containment, virus-scan hook at deployment.
- URL ingestion: SSRF allowlist/denylist, no link-local/metadata ranges, redirect re-validation.
- CSP without `unsafe-eval` in production; cookie attributes set per deployment instead of globally rewritten.
- Rate limits per route class; LLM calls metered per workspace.
- Audit every privileged mutation.

---

## 12. Observability and evaluation

- **Product traces:** `AITrace` stays visible in the Studio (stages, chunks, tokens, latency, errors).
- **System metrics:** request rate/errors/duration, LLM latency by provider/model, job depth/age/failures, token spend. Exposed at `/metrics`.
- **Logs:** structured JSON with request ID, user/workspace hash, route, status, duration.
- **Evaluation:** retrieval metrics are measured; answer quality is only claimed when an expert-labelled set exists. Farmer feedback is a signal, not a benchmark.

---

## 13. Deployment

- **API:** `uvicorn app.main:app` behind nginx/TLS.
- **Worker:** same image, `python -m workers.main`, no public port.
- **Postgres:** PostGIS + pgvector image, one primary, backups and migration job.
- **Frontend:** static build served by nginx/CDN. The API's SPA fallback is removed (or kept dev-only) so there is one topology.
- **Object storage:** local volume for single-node; S3-compatible when hosted.
- **Config:** environment variables validated at startup; no hosting-specific hacks in middleware.

---

## 14. Migration roadmap

| Phase | Work | Exit criteria |
|---|---|---|
| 0. Guardrails | Import-linter contracts; Playwright smoke; CI Postgres with extensions + migrations | Rules and tests fail on violations |
| 1. Composition root | App factory; move the four inline endpoints to `api/farmer`; extract `FarmerAskService` | `main.py` < 200 lines; one chat implementation |
| 2. AI convergence | All calls through `providers`; delete `llm/provider.py`, `services/llm.py`, `agents/`, `crews/` | One model-call path; CrewAI removed from deps |
| 3. Worker | Separate entrypoint, leases, reaper, concurrency | Restart mid-job requeues; API has no worker task |
| 4. Retrieval | pgvector + tsvector SQL behind the interface; benchmark | Same or better hit-rate/MRR on the golden set at lower latency |
| 5. Module boundaries | Move files into `core/platform/domain/knowledge/ai/api`; delete lazy imports where possible | Import contracts pass; no cycles |
| 6. Frontend | Token file, primitives, one client, TS boundary | No raw hex in pages; one header implementation |
| 7. Product IA | Five farmer loops; Studio knowledge ops | Route redirects; deferred pages removed |

Each phase is independently shippable. No phase requires a rewrite or a big-bang merge.

---

## 15. Decisions

Every choice above is recorded with context, consequences and alternatives in `ARCHITECTURAL_DECISIONS.md` (ADR-001 … ADR-015).
