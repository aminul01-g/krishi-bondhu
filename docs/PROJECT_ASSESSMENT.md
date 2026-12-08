# Project Assessment — Krishi Bondhu (Mission Six)

**Date:** 2026-12-08 · **Branch:** `mission/innovation-six` (from `mission/transformation` @ `404103a`)
**Method:** source-code inspection, baseline test execution, prior-mission document review. No claim below rests on README prose alone.

## 1. What the product actually is today

Krishi Bondhu is a **two-surface agricultural platform**, not a chatbot demo:

- **Farmer surface (Bengali-first PWA):** Ask (chat/voice/photo with citations), Today/dashboard, My Farm (diary, field hub/PostGIS plots), Market, Help/emergency — `frontend/src/App.jsx:84-105`.
- **Krishi Studio (`/studio/*`, same auth):** workspace/RBAC knowledge operations — providers & models, knowledge bases, documents/jobs, RAG playground + retrieval explorer, evaluation, farmer-feedback queue, agents, workflows, traces, analytics — `frontend/src/App.jsx:107-127`.
- **Backend:** FastAPI (`backend/app/main.py`, 1,128 lines) + SQLAlchemy/Alembic (migrations `0001`–`0017`), Postgres+PostGIS/pgvector in Docker, Redis, SQLite fallback for local dev/tests.

## 2. Baseline measured this mission (before any change)

| Check | Command | Observed result |
|---|---|---|
| Backend tests | `cd backend && .venv/bin/python -m pytest -q` | **159 passed** |
| Frontend tests | `cd frontend && npx vitest run` | **22 passed** (5 files) |
| Frontend build | `npx vite build` | OK (PWA precache generated) |
| Git state | `git status` | clean on `mission/transformation` |

After mission-six changes: **210 backend passed, 33 frontend passed, build OK** (see `IMPLEMENTATION_REPORT.md`).

## 3. What genuinely works

- **Conversational path:** `IntelligenceOrchestrator` (`backend/app/intelligence/orchestrator.py`) — farmer-context assembly → KB/legacy-corpus retrieval → intent tools (weather/water/market/soil…) → grounded synthesis → `guard_advice` safety layer → persisted conversation + traces. Workspace-provider LLMs preferred, env LLM fallback, CrewAI final fallback.
- **Feature path:** deterministic services (Hargreaves-Samani irrigation + DP optimizer, market trends, yield RF, vision 3-tier, finance, emergency) via 158 router endpoints across `backend/app/api/endpoints/`.
- **Studio platform:** encrypted provider credentials (Fernet, never returned), model registry by role, async ingestion (`parse→chunk→embed→index` with job retries/lease), BM25/dense/hybrid-RRF retrieval, evaluation runs with exact deterministic metrics + labeled proxies, sequential workflow executor, audit log, traces.
- **Knowledge spine:** KBs tagged crop/region/season/authority/trust; document review workflow; rejected docs excluded from retrieval (`backend/app/rag/retrieval.py:130-141`).
- **Farmer feedback loop:** thumbs up/down with cited chunks stored for curator triage.

## 4. What is partial, demo-grade, or broken (honest)

| Area | State | Evidence |
|---|---|---|
| Live LLM providers | **Unverified** — no `.env`/keys in this environment; contract-tested via `httpx.MockTransport` + Mock adapter only | `docs/AI_PROVIDER_INTEGRATION.md`, roadmap backlog #1 |
| Farmer-chat confidence | Was a flat ~0.6 regardless of retrieval quality | `orchestrator.py` `_confidence` (pre-mission-six) → **fixed Slice A** |
| Open-ended questions with no corpus evidence | Semantic retrieval always returns top-4; no abstention path | legacy corpus `retrieval.py` → **mitigated Slice A** (evidence gate + prompt abstention) |
| Crop-photo diagnosis | Any image (dark/blurry/corrupt) went to vision tiers; tier-3 is canned text | `vision_service.py` → **quality gate added Slice B**; offline tier still canned (labeled) |
| Yield model | Random Forest trained on 800 **synthetic** rows; committed `.pkl` is Git-LFS pointer | README "Features"; `backend/scripts/train_yield_model.py` |
| Vision accuracy | **Never measured** on Bangladeshi field images; domain shift unknown | README admission; no field eval set exists |
| Market data | Prophet on live history when available, else calibrated seasonal model; distances via PostGIS | `market_service.py` |
| NDVI | Weather-derived estimate flagged `ndvi_estimated`, not satellite | README "Features" |
| Dense semantic retrieval (farmer corpus) | Requires multilingual MiniLM + torch; unavailable in minimal envs → keyword fallback | `intelligence/retrieval.py:_ensure_embeddings`; confirmed this session (no torch) |
| Evaluation metrics | No NDCG@K | `rag/metrics.py` → **added Slice C** |
| Knowledge-level contradiction/gap analysis | Did not exist | → **added Slice D** |
| Realistic Bengali eval set | Did not exist | → **added Slice E** (20 items) |

## 5. Architectural observations

- **Dual conversational paths** (orchestrator vs CrewAI personas) are intentional but costly: CrewAI agents do not call tools; deterministic logic lives behind feature endpoints. Any new farmer capability must decide its path explicitly.
- **`main.py` is a 1,128-line composition root** with inline `/api/chat`, `/api/upload_image`, `/api/upload_audio`, WebSocket manager, scheduler. New endpoints belong in `api/endpoints/` routers (mission-six followed this).
- **Retrieval scale honesty:** BM25/hybrid are computed in Python over the workspace chunk set (identical scores SQLite/Postgres) — correct for current scale, not a substitute for pgvector HNSW at large scale.
- **Security posture is real but partial:** Fernet-encrypted credentials, workspace isolation, SSRF-guarded URL fetch, rate limiting (optional slowapi), prompt-injection framing (documents as untrusted context), TTS path-traversal fix. Remaining items in `TECHNICAL_DEBT.md`.

## 6. Distinctiveness (what competitors don't combine)

Prior competitive research (`docs/COMPETITIVE_PRODUCT_ANALYSIS.md`, `INDEPENDENT_PRODUCT_RESEARCH.md`) found Plantix/PlantVillage-class tools strong at single-purpose diagnosis but weak at: (a) Bengali-first cited answers over *your own* curated KB with trust levels, (b) a farmer-feedback→corpus-fix loop, (c) provider-neutral RAG experimentation with deterministic evaluation. Krishi Bondhu's "knowledge spine + Studio" remains its differentiator; commercial diagnosis apps are not being cloned.

## 7. Verdict

The existing architecture **can** support the larger vision incrementally — it already contains the hard parts (workspace isolation, ingestion pipeline, deterministic domain services, evaluation). The binding constraints are evidence quality (verified providers, field-validated vision, expert-reviewed corpora), not missing CRUD. Mission six therefore invested in trust/evidence infrastructure (Slices A–E) rather than more surface area.

*Related:* `EXISTING_ARCHITECTURE.md`, `EXISTING_FEATURE_INVENTORY.md`, `TECHNICAL_DEBT.md`, `docs/FINAL_REASSESSMENT_REPORT.md` (prior mission), `docs/innovation/IMPLEMENTATION_REPORT.md` (irrigation optimizer).
