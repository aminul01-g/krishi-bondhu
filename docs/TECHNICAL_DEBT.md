# Technical Debt & Known Limitations

Ordered by farmer-risk, then engineering cost. "Owner" = what unblocks it.

| # | Debt | Evidence | Risk / impact | Unblocked by |
|---|---|---|---|---|
| D1 | **No live-provider verification.** All provider paths proven only via Mock adapter + `httpx.MockTransport` contracts. | Roadmap #1; no `.env` in repo | A provider breaking change/quirk ships undetected; farmer chat quality unmeasured end-to-end | Owner supplies test keys (Gemini/Groq/OpenAI-compatible) once |
| D2 | **Vision accuracy never measured** on Bangladeshi field photos; tier-3 returns canned text (labeled degraded, but still text a farmer may over-trust). | `vision_service.py:OFFLINE_RESPONSES` | Misdiagnosis → wrong chemical use, livelihood harm | Field dataset + expert labels; until then quality gate + uncertainty language (Slice B) |
| D3 | **Yield model synthetic-trained** (800 formula-generated rows, seed 42); NDVI at inference is weather-derived estimate. | README; `train_yield_model.py` | Point predictions can mislead planting decisions | Real farm-yield data partnership (DAE/BARI trial data) |
| D4 | **`main.py` monolith (1,128 lines)** — inline chat/image/audio endpoints duplicate orchestrator plumbing 3×. | `main.py` `/api/chat`, `/api/upload_image`, `/api/upload_audio` | Every chat change touches 3 copies; regression-prone | Refactor into routers (behavior-preserving, test-first) |
| D5 | **Dual conversational paths** (orchestrator vs CrewAI personas that don't call tools). | README architecture note | Two behaviors to keep in sync; CrewAI path can hallucinate tool results it never called | Decide: retire CrewAI chat fallback or bind real tools |
| D6 | **Python-side retrieval ranking** over workspace chunks (no pgvector HNSW). Identical scores, but O(chunks) per query. | `rag/retrieval.py` docstring | Latency at institutional corpus scale | Postgres CI + SQL-side ranking (roadmap #2) |
| D7 | **Farmer-corpus semantic leg fragile**: needs torch + multilingual model download; minimal envs silently degrade to keyword. | `intelligence/retrieval.py`; confirmed mission six (`No module named 'torch'`) | Bengali semantic quality varies by deployment | Ship cached embeddings or a bundled small model; surface leg in health endpoint |
| D8 | **No parent-child retrieval / context compression**; reranker has no bundled preset (bring-your-own config only). | Roadmap #3 | Long manuals retrieve weakly | Eval-first: add only if ablation (Slice E harness) shows gain |
| D9 | **No LLM-judge evaluation** (faithfulness/relevancy). Proxies are labeled token-overlap, by design. | `rag/metrics.py` | Answer quality beyond retrieval is unmeasured | Opt-in judge model config + cost display (roadmap #4) |
| D10 | **Workflow editor is sequential builder**, not a canvas; executor semantics are real but limited to linear chains. | Roadmap #5 | Advanced users can't branch/parallelize | React Flow over existing graph API when demand exists |
| D11 | **Studio playground chat not streamed** (farmer chat is). | Roadmap #6 | Slow perceived generation for long answers | SSE endpoint reusing adapters' streaming flags |
| D12 | **Vision/audio model roles exist but playground execution is text-only**; farmer image path uses VisionService chain, not workspace vision models. | Roadmap #7 | Two vision stacks to maintain | Route upload_image through workspace vision config when present |
| D13 | **Deprecated FastAPI patterns**: `@app.on_event` startup/shutdown (warnings), `datetime.utcnow()` in places, `declarative_base` MovedIn20 warning. | pytest warnings (152) | Future FastAPI major breakage | Lifespan handlers; aware datetimes (mechanical) |
| D14 | **Heavy optional deps** (torch, transformers, prophet, librosa…) in `pyproject.toml`; `uv lock` resolution noted unsatisfiable in comments. | `backend/pyproject.toml:59-64` | Install friction; CI time | Split extras (heavy) — partially done via `requirements-heavy.txt` |
| D15 | **`app/utils/vector_utils.py` identifier interpolation** flagged in `SECURITY.md` (allowlist refactor pending). | Roadmap #9 | SQL-injection surface if identifiers ever become user-controlled | Allowlist mapping (small, security-first) |
| D16 | **Trace retention scheduler not wired** (endpoint exists); no per-workspace quotas/billing; no SSO. | Roadmap #8 | Unbounded trace growth in long-lived deploys | External cron for purge endpoint (documented) |
| D17 | **Eval reference answers are starter-corpus grounded, not expert-reviewed.** Bengali dataset (Slice E) needs agronomist sign-off before generation-quality claims. | `agri_eval_bn.json` description | Overstated answer-quality claims if misread | Expert review partnership |
| D18 | **Market/weather freshness** depends on external feeds whose BD-official API availability is unverified; fallbacks are labeled but weaker. | `DATA_SOURCE_REGISTER.md` | Stale advice if fallback presented as live | Verified feed partnerships (DAM/BMD) |

**Deliberately not debt:** synthetic-data flags (`simulated_data_used`), evidence-quality surfacing, and proxy-metric labeling are honesty features — removing them to look stronger would be a regression.
