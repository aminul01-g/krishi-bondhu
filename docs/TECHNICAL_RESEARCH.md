# Technical Research (Mission Six synthesis)

**Provenance:** Prior in-repo research (`docs/RAG_ARCHITECTURE.md`, `docs/RAG_REASSESSMENT.md`, `docs/AI_ARCHITECTURE_AUDIT.md`, `docs/innovation/MARKET_RESEARCH.md`, `docs/AI_PROVIDER_INTEGRATION.md`) + mission-six measurements. Framework capabilities below describe what the frameworks offer; Krishi Bondhu's *actual* wiring is in `EXISTING_ARCHITECTURE.md`.

## RAG stack landscape

| Approach | What prior research/code established | Mission-six verdict |
|---|---|---|
| Dense embeddings (multilingual MiniLM) | Best cross-lingual (bn question → en doc) potential; needs torch/model in farmer path | **Unmeasurable in this env** (torch absent) — ablation records unavailable honestly; measure when provisioned |
| BM25 (Okapi, app-computed) | Portable, deterministic, strong on exact agronomic terms (crop names, chemicals) | Measured NDCG@4 0.652 (starter corpus) |
| Keyword overlap | Trivial baseline, surprisingly strong on tiny corpus w/ tags | Measured best NDCG@4 0.701 — hybrid complexity must *beat* this to justify itself |
| Hybrid RRF (dense+BM25 / BM25+keyword) | Standard robust choice at scale | Measured 0.680 (BM25+keyword RRF) — does **not** beat keyword here; scale changes the calculus |
| Reranking (cross-encoder) | Mock + adapter protocol exist; no bundled preset | Eval-gated (I-06/I-18 family); latency/cost must be paid back in NDCG |
| Query rewriting / multi-query | Exists optionally in Studio paths | Ablation-gated (I-27) before farmer-default |
| HyDE / contextual retrieval | Literature-supported for short queries | Experimental only (I-28), after baseline ablation |
| Parent-child chunks | Common for manuals | Eval-gated (I-06) |
| Graph retrieval | Multi-hop promise | Experimental (I-08) with provenance; extraction error is the blocker |
| pgvector HNSW | Correct at institutional scale | Premature now (I-20); Python ranking scores identical by design |

## Frameworks in/around the codebase

- **FastAPI + SQLAlchemy async + Alembic** — incumbent; `@app.on_event` deprecation debt (D13).
- **CrewAI 1.x** — persona agents; code targets 1.x API (0.28 pin broke imports previously). Agents do not call tools (D5).
- **LangChain** — embeddings/LLM integrations present (`langchain-google-genai` etc.); core retrieval is custom code, deliberately, for score transparency. Prior research compared LlamaIndex/Haystack/Dify/RAGFlow: none adopted wholesale — KB/ingestion/eval were already built and agriculture-specific (spine tags, safety guard).
- **Prophet** — market trend fitting on live history when available; seasonal fallback otherwise.
- **sentence-transformers** — multilingual MiniLM farmer-corpus embeddings (lazy, cached to `app/models/kb_embeddings.npz` when loadable).
- **Pillow/numpy** — Slice B quality gate (OpenCV remains only in Tier-3 damage heuristic).

## Key technical findings this mission

1. **Keyword beat hybrid on the realistic set** (see EXPERIMENTS.md) — small corpus + tag-rich docs + exact term overlap (crop/chemical names) favor lexical methods; Bengali questions with English corpus terms are the expected dense win, currently unmeasurable here.
2. **Insufficient-evidence questions always retrieve *something*** (2/2 any-hit) — retrieval spam is the default failure mode; evidence gating (I-01) is therefore not optional polish.
3. **NDCG@K exposed ranking-quality differences** invisible to hit-rate (all methods 0.722 hit; NDCG 0.652–0.701 spread) — justify metric investment.
4. **Contradiction detection is extractable deterministically** for numeric recommendations (unit-normalized), without an LLM — preferable for auditability in a safety-relevant domain.

## Decision principles carried forward

Measure on BD-realistic data before adopting advanced RAG/prod LLM judge/vision upgrades; keep every score inspectable (raw scores in traces/citations); prefer deterministic components where the domain is regulated (doses, prices, weather) and reserve LLMs for language tasks.
