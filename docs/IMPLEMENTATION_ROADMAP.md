# Implementation Roadmap & Delivery Record

## Delivered in this transformation (branch `mission/transformation`)

### Slice 1 — Core journey (Definition of Done) ✅
- [x] Repository audit + architecture docs (this set)
- [x] Workspaces/RBAC + default-workspace backfill-by-creation; workspace-scoped APIs
- [x] Provider connections (encrypted credentials, rotation, test-connection, discovery),
      model configurations with roles/capabilities/defaults/pricing
- [x] Provider adapters: OpenAI-compatible, Gemini, Anthropic, Hugging Face, Mock, Local
- [x] Knowledge bases, documents (upload/text/URL/replace/re-index), ingestion jobs
      (DB-poll worker, retries, progress, idempotency), chunking strategies, embeddings
- [x] Vector storage abstraction (canonical JSON + pgvector mirror on Postgres),
      BM25 (portable) + dense + hybrid RRF + keyword, metadata filters
- [x] RAG configurations, retrieval explorer, playground conversations/messages,
      model comparison, citations, traces + analytics
- [x] Farmer path preserved; corpus seeded as system KB; orchestrator workspace-KB
      retrieval behind `KB_RAG_ENABLED`
- [x] Studio frontend (`/studio/*`) wired to real endpoints; farmer Bengali UI untouched

### Slice 2 — Depth ✅
- [x] Evaluation datasets/items/runs: exact retrieval metrics + labeled proxies + snapshots
- [x] Agent studio: templates, model/KB/tool bindings (real tool registry only)
- [x] Workflows: validated graph CRUD + sequential executor (ingest/retrieve/generate/summarize/output)
- [x] Traces explorer with filters/purge; usage analytics; audit log

### Slice 3 — Release readiness ✅ (code + docs)
- [x] Full docs set, `.env` keys, PostGIS+pgvector Docker image, README platform section
- [x] Backend + frontend tests for all new modules; existing suites kept green

## Verification record

See the final implementation report in the PR/session summary for exact command
output. Summary of gates:

- Backend: `pytest` (existing farmer suites + `test_platform_studio.py` +
  `test_provider_adapters.py`) — MockTransport + Mock adapter, no live keys.
- Frontend: `vitest`, `eslint`, `vite build` for `/studio` pages.
- Docker/Postgres: image + migration `0015` provided; **not** executed in the
  authoring environment (no Docker daemon) — run `docker compose up --build`
  and `alembic upgrade head` to verify on your machine, then a live-provider
  smoke test with real credentials.

## Remaining / future work (honest backlog)

1. **Live-provider verification** with real OpenAI/Gemini/Anthropic/Groq/Ollama
   credentials; add per-provider smoke tests behind env-gated markers.
2. **pgvector-native ranking** in SQL (HNSW) once a Postgres CI service exists;
   today ranking uses canonical vectors (identical results, Python-side).
3. **Parent-child retrieval & context compression**; dedicated reranker
   provider presets (e.g. Cohere/Jina) beyond the adapter protocol hook.
4. **LLM-judge evaluation** (faithfulness/relevancy) as an opt-in evaluator
   model with cost display — deliberately not faked with proxies.
5. **Visual canvas workflow editor** (React Flow) — backend executor + node
   validation already exist; the shipped editor is a structured sequential
   builder over the same graph API.
6. **Streaming chat** in the playground (adapters declare support; SSE endpoint
   for studio chat not yet wired).
7. **Vision/audio model execution** from the playground (roles/config exist;
   farmer image path still uses the existing VisionService chain).
8. **Trace retention scheduler** (endpoint exists; schedule externally),
   per-workspace quotas/billing, SSO/OAuth, TypeScript frontend migration.
9. Refactor legacy `app/utils/vector_utils.py` identifier interpolation behind
   an allowlist (flagged in SECURITY.md).
