# Evaluation Methodology

## Principles

1. **Deterministic first.** Retrieval metrics (hit rate, Recall@K, Precision@K, MRR, NDCG@K) are exact computations against expected ids — reproducible, no model fees, no judge variance.
2. **Proxies are labeled.** Answer-quality numbers from token overlap are named `*_proxy` in code, API, and UI. They are never presented as LLM-judge faithfulness.
3. **Insufficient-evidence is a first-class case.** Items with no expected documents measure *any-hit rate* (false-positive retrieval) instead of being silently dropped or diluted into averages.
4. **Slice by category.** Aggregate scores hide exactly the failures that matter (Bengali cross-lingual recall); every run/ablation reports per-category results (bengali / english / mixed / insufficient / conflicting / multi-doc / region / season).
5. **Config snapshot.** Studio eval runs snapshot dataset, KBs, method, models, top_k, threshold on the run record. Offline ablation writes full JSON with dataset version + timestamp.

## Datasets

- **Studio datasets:** user-created in the Evaluation Lab (items: question, reference answer, expected chunk/doc ids, metadata).
- **Bundled realistic set (`rag/agri_eval_bn.json`, v2026-12-08.v1):** 20 items modeled on real BD farmer questions in Bengali script, English, and mixed Banglish; expected ids reference the starter corpus for offline use. Reference answers are starter-corpus-grounded drafts — **expert review pending** before generation-quality claims (D17).

## Metrics (`rag/metrics.py`)

| Metric | Type | Definition |
|---|---|---|
| retrieval_hit_rate | exact | ≥1 expected item in retrieved set |
| recall_at_k | exact | retrieved expected / expected total |
| precision_at_k | exact | retrieved expected / retrieved count |
| mean_reciprocal_rank | exact | mean 1/first-relevant-rank |
| mean_ndcg_at_k | exact | binary NDCG@K (mission-six addition) |
| citation_presence_rate | exact presence check | answer contains `[n]` |
| answer_context_overlap_proxy | **proxy** | token overlap answer↔context |
| answer_reference_overlap_proxy | **proxy** | token overlap answer↔reference |
| avg_latency_ms / total_prompt_tokens_reported | measured | only values actually measured/reported |

NDCG details: DCG = Σ relᵢ/log₂(rankᵢ+1); IDCG from the count of relevant items that exist; items with zero expectations contribute 0 to NDCG in Studio aggregates (documented behavior) and are excluded + separately reported in the offline ablation.

## Ablation protocol (offline)

`backend/scripts/run_retrieval_ablation.py`: fixed corpus (starter, 14 docs), fixed dataset version, top_k=4 (farmer default), methods keyword/BM25/hybrid-RRF, dense attempted via the production RetrievalLayer and recorded unavailable with reason when the environment lacks torch/model. Insufficient-evidence items: any-hit rate. Output: date-stamped JSON in `docs/experiments/` (historical experiments never overwritten).

## LLM-as-judge (future, I-18)

Opt-in only: pinned judge model + prompt/version recorded, cost displayed pre-run, scores labeled as judgments with run variance. Until then, no judge numbers exist in this product — by design.

## Threats to validity

- Tiny starter corpus (14 docs) → ablation deltas are directional; do not generalize NDCG values beyond this corpus.
- Expected ids encode *starter-corpus* relevance; a good answer from a different valid doc counts as a miss.
- Bengali items fail lexically against English corpus text — this measures cross-lingual gap, not "Bengali support broken" in the UI (UI/prompts are bilingual; dense leg is the missing measurement).
- Reference answers unreviewed by agronomists.
