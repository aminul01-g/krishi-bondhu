# Existing Feature Inventory (verified in source, 2026-12-08)

Status key: **WD** works & deterministic-tested · **WP** works partially / needs live credentials · **DEMO** demonstration-grade or synthetic-trained · **NEW6** added in mission six.

## Farmer surface

| Feature | Where | Status |
|---|---|---|
| Bengali/English chat (streaming SSE, citations, tool traces) | `ChatPage.jsx`, `chat_stream.py`, orchestrator | WD (generation quality depends on configured LLM) |
| Voice ask (STT) + Bengali TTS reply | `main.py:/api/upload_audio`, `services/audio.py`, `tts.py` | WP (needs STT provider keys) |
| Photo ask (vision findings → cited explanation) | `main.py:/api/upload_image`, `vision_service.py` | WP (HF/Groq keys; tier-3 canned, labeled) — **NEW6:** quality gate (`image_quality.py`) |
| Evidence-quality badge + abstention | `intelligence/evidence.py`, ChatPage | **NEW6** |
| Dashboard / Today alerts, seasonal tasks | `DashboardPage.jsx`, alerts router/service | WD |
| Farm diary + FieldHub (PostGIS plots) | `DiaryPage`, `FieldHubPage`, `geospatial_service.py` | WD |
| Market prices + 7-day trend, sell/hold advice | `MarketPage`, `market_service.py` | WP (live DAM feed availability varies; seasonal fallback labeled) |
| Soil test interpretation | `SoilPage`, `soil.py` | WD |
| Water/irrigation advice + DP optimizer plan | `WaterPage`, `water.py`, `irrigation_optimizer.py` | WD (19 tests; assumptions documented) |
| Planner / crop calendar guidance | `PlannerPage`, `planner.py` | WD (rule-based windows) |
| Emergency reporting + helpline/DAE offices | `EmergencyPage`, `emergency.py`, `data/agriOffices.js` | WD |
| Yield prediction | `yield_service.py`, `models/yield_model.pkl` | **DEMO** (synthetic-trained; NDVI estimated, flagged) |
| Finance/credit/insurance/schemes | `finance.py`, `finance_service.py` | WP (heuristics; scheme data seeded) |
| Community/marketplace/traceability/sustainability/finance pages | farmer nav | **Deferred** (routes redirect; backend endpoints remain) |
| Offline queue (IndexedDB) + PWA | `useOffline.js`, vite-plugin-pwa | WD |

## Krishi Studio

| Feature | Where | Status |
|---|---|---|
| Workspaces + roles (owner/editor/viewer), isolation | `workspaces.py`, `platform_common.py` | WD |
| Provider connections (encrypted keys, test-connection, discovery, rotation) | `providers.py`, adapters in `app/providers/` | WP (Mock/contract-tested; live unverified) |
| Model registry by role (chat/embedding/rerank/vision/audio) + pricing | `providers.py` models endpoints | WD |
| Knowledge bases (crop/region/season/authority/trust tags) | `knowledge.py`, `KnowledgeBasesPage` | WD |
| Document upload (PDF/DOCX/TXT/MD/CSV/XLSX/HTML/JSON), text, SSRF-guarded URL; dedupe, versioning, re-index | `knowledge.py`, `rag/parsing.py`, `url_fetch.py` | WD |
| Async ingestion jobs (parse→chunk→embed→index, retries, lease) | `jobs/worker.py`, `rag/ingestion.py` | WD |
| Chunking strategies (fixed/recursive/paragraph/sentence) + chunk inspection | `rag/chunking.py`, KB detail page | WD |
| Retrieval: dense / BM25 / keyword / hybrid RRF + metadata & similarity filters | `rag/retrieval.py`, RetrievalExplorer | WD |
| Reranking when a rerank model is configured | `playground_service.py`, `rag.py` retrieve | WP (no bundled reranker preset; Mock reranks) |
| Playground conversations, model compare, citations, traces | `rag.py`, `playground_service.py` | WD |
| Evaluation datasets/items/runs: hit-rate, Recall@K, Precision@K, MRR + labeled proxies | `evaluations.py`, `evaluation_service.py`, `rag/metrics.py` | WD — **NEW6:** NDCG@K (`mean_ndcg_at_k`) |
| Bengali realistic eval dataset (20 items) + seed endpoint | `rag/agri_eval_bn.json`, `eval_dataset.py` | **NEW6** |
| Retrieval ablation (keyword/BM25/hybrid; dense when available) | `scripts/run_retrieval_ablation.py` | **NEW6** |
| Knowledge intelligence (contradiction candidates, coverage gaps) | `services/knowledge_intelligence.py`, `/knowledge-bases/{id}/intelligence`, Studio page | **NEW6** |
| Agents (templates + bindings to models/KBs/tools) | `agents.py`, `AgentsPage` | WD |
| Workflows: validated graph CRUD + sequential executor (ingest→retrieve→generate/summarize) | `workflows.py`, `workflow_service.py` | WD (visual canvas is a structured builder, roadmap #5) |
| Traces explorer, usage analytics, audit log | `traces.py` | WD |
| Farmer feedback queue → curator triage | `feedback.py`, `FeedbackPage` | WD |

## Cross-cutting

| Feature | Status |
|---|---|
| Auth (JWT), onboarding + intent fork (farmer/builder/org) | WD |
| Rate limiting (slowapi optional degradation), security headers/CSP, WS auth + connection cap | WD |
| Agricultural safety guard (chemical advice handling notes, uncertain-diagnosis marking) | WD |
| Tests: backend 210 passed / frontend 33 passed (mission-six end state) | WD |
| Live-provider verification, field-validated vision, expert-reviewed corpus | **Missing** (needs credentials/data/partnerships — see `TECHNICAL_DEBT.md`) |
