# Experiments Log

Historical evidence is preserved untouched (`backend/models/yield_model.pkl`, prior `docs/innovation/*`, earlier audits). New experiments are date-stamped under `docs/experiments/`.

## E-2026-12-08-A — Retrieval ablation on starter corpus (mission six)

- **Question:** On realistic BD agriculture questions (bn/en/mixed), how do keyword, BM25, and keyword+BM25 RRF hybrid compare? Does dense semantic retrieval beat them?
- **Setup:** Corpus `app/intelligence/knowledge_corpus.py` (14 docs) · Dataset `rag/agri_eval_bn.json` v2026-12-08.v1 (20 items; 18 scored + 2 insufficient-evidence) · top_k=4 · Script: `backend/scripts/run_retrieval_ablation.py` · Output: `docs/experiments/retrieval_ablation_2026-12-08.json` (full per-item results).
- **Reproduce:** `cd backend && .venv/bin/python scripts/run_retrieval_ablation.py`

### Observed results (measured this session)

| Method | Hit | Recall@4 | Prec@4 | MRR | NDCG@4 | Insufficient any-hit |
|---|---:|---:|---:|---:|---:|---:|
| keyword | 0.722 | 0.694 | 0.292 | 0.722 | **0.701** | 1.000 (2/2) |
| BM25 | 0.722 | 0.694 | 0.292 | 0.644 | 0.652 | 1.000 (2/2) |
| hybrid BM25+keyword RRF | 0.722 | 0.694 | 0.292 | 0.694 | 0.680 | 1.000 (2/2) |
| semantic_dense | — | — | — | — | — | unavailable: embedding model/torch absent in env (recorded, not faked) |

### Per-category (keyword; BM25/hybrid identical except where noted)

| Category (n) | Keyword hit / NDCG | Notes |
|---|---|---|
| bengali (6) | 0.17 / 0.167 | **Cross-lingual failure**: Bengali-script queries vs English corpus text; only tag-overlap saves 1/6. BM25 & hybrid identical. |
| english (4) | 1.00 / 1.000 | Exact agronomic terms match. |
| mixed_language (3) | 1.00 / 1.000 | English technical terms carry retrieval. |
| multi_document (2) | 1.00 / 0.807 (BM25 0.653) | Ranking quality differs where hit-rate saturates — NDCG earns its place. |
| conflicting_sources (1) | 1.00 / 1.000 | Both fertilizer sources retrieved. |
| region_specific (1) | 1.00 / 1.000 (BM25 0.431) | n=1, directional only. |
| season_sensitive (1) | 1.00 / 1.000 | n=1, directional only. |

### Conclusions (measured, bounded)

1. On this tiny tag-rich corpus, **keyword ≥ hybrid > BM25** by NDCG; hit-rate saturates and cannot discriminate (0.722 for all). Advanced retrieval must beat the lexical baseline *on BD-realistic data* to justify latency/cost — currently unproven here.
2. **The Bengali category is the real gap** (0.17 hit for all lexical methods). The hypothesized fix is the multilingual dense leg, which this environment cannot run (no torch, no cached multilingual model). Next experiment is predetermined: provision it, rerun this exact command, publish either outcome.
3. **Insufficient-evidence questions retrieve spurious hits 2/2** — retrieval abstention cannot be delegated to the retriever; the Slice A evidence gate is load-bearing.
4. Micro-benchmark (same session, 14 docs): keyword ~0.2 ms/query, BM25 ~0.3 ms/query (model loading excluded; corpus trivially small — not a scalability claim).

### Limitations

14-document corpus; 18 scored items (several categories n=1–2); expected ids are starter-corpus-specific; reference answers not expert-reviewed. Values must not be quoted as product benchmarks beyond this setup.

## Prior experiments (preserved, not rerun)

- Irrigation optimizer evaluation: `docs/innovation/EVALUATION_REPORT.md` (19 tests, assumptions documented there).
- Yield model training: `backend/scripts/train_yield_model.py` (synthetic generator, seed 42 — historical; see D3).
- Phase-wise service tests: `backend/tests/test_phase1_data_realism.py`, `test_phase2_domain_depth.py`, `test_phase3_services.py`.
