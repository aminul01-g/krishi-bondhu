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

## Mission Six additions (2026-12-08, branch `mission/innovation-six`)

Delivered and verified (210 backend tests, 33 frontend, live browser journeys incl. a second local-Chromium run — see `IMPLEMENTATION_REPORT.md`):

- **Evidence-quality gate + abstention** in farmer answers (`app/intelligence/evidence.py`): confidence is capped by retrieved-evidence level; insufficient evidence instructs honest abstention; badge in chat (`Evidence: strong/none · confidence …%`).
- **Context-aware KB retrieval** (`filter_kb_ids_by_context`): farmer season/region/crops prefer matching spine-tagged KBs, graceful widening otherwise.
- **Photo-quality gate** (`app/services/image_quality.py`): dark/blurry/tiny/unreadable crop photos are refused or warned before any vision tier runs.
- **NDCG@K** in evaluation metrics (`mean_ndcg_at_k`) + Studio display.
- **Knowledge Intelligence** (`app/services/knowledge_intelligence.py`, `/knowledge-bases/{id}/intelligence`, Studio page): cross-document numeric contradiction candidates with provenance + crop/topic coverage gaps.
- **Realistic Bengali/English eval dataset** (20 items, `app/rag/agri_eval_bn.json`) with idempotent Studio seed endpoint, and a reproducible **retrieval ablation** (`backend/scripts/run_retrieval_ablation.py`): keyword NDCG@4 0.701 > hybrid 0.680 > BM25 0.652 on the starter corpus; Bengali-only questions hit 1/6 lexically; dense leg recorded unavailable in this env (no torch/model cache).
- **B-02 fix** (found by live simulation): default-workspace creation race on SQLite (per-user lock + IntegrityError recovery) and stdlib-logger structlog-kwargs crash (`_StdlibCompatLogger`).

Backlog unchanged above; mission-six prioritization and next steps: `IDEA_SELECTION_REPORT.md`, `INNOVATION_PROGRESS.md` (next: provision multilingual embedding → rerun ablation; I-12 gap-report job; live-provider smoke when keys exist; Docker verification where a daemon is available).
