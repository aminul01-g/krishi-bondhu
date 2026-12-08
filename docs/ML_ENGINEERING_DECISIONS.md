# ML Engineering Decisions

Each decision: problem → approach → why → baseline → evidence → limitation. (Methodology detail: `EVALUATION_METHODOLOGY.md`; runs: `EXPERIMENTS.md` / `AGRICULTURAL_AI_EVALUATION.md`.)

## M1. Evidence-quality scoring instead of flat confidence
- **Problem:** farmer answers carried ~0.6 confidence regardless of retrieval quality — a fabricated number. **Approach:** deterministic scoring over retrieved evidence (top-score bucket × source count × successful tools, simulated cap). **Why not learned:** no labeled "answer supported?" dataset exists; a transparent heuristic with visible inputs beats an uncalibrated model. **Baseline:** previous flat 0.6±bonuses. **Evidence:** unit tests pin level/cap behavior (`test_evidence_quality.py`, 9 tests); ablation shows insufficient-evidence items retrieve spurious hits 2/2, motivating the gate. **Limitation:** buckets are heuristics across 3 score scales; revisit with labeled support data.

## M2. Retrieval strategy: measure before upgrading
- **Problem:** dense vs BM25 vs hybrid for bn/en BD questions. **Approach:** offline ablation on realistic dataset (Slice E) with NDCG@K etc. **Result:** keyword 0.701 > hybrid 0.680 > BM25 0.652 NDCG@4; dense unavailable in env (no torch/model cache). **Decision:** keep current multi-method configurability; do **not** default farmer path to a "more advanced" method without beating keyword on BD data. Studio hybrid remains available/projected at scale. **Limitation:** 14-doc corpus, 18 scored items — directional, not a benchmark claim.

## M3. Photo-quality gate before vision models
- **Problem:** disease tiers guess on unusable photos. **Approach:** deterministic image statistics (brightness/size/Laplacian variance). **Why not ML:** quality failure modes are physical (dark/blur/small); a learned gate needs labeled photo-quality data we don't have. **Baseline:** no gate (previous behavior). **Evidence:** 9 tests incl. real generated images; two pre-existing fallback tests updated to valid photos (gate correctly rejects their fake JPEG bytes — see BUGS_AND_FIXES B-01). **Limitation:** thresholds heuristic for phone photos.

## M4. No new disease classifier this mission
- **Problem:** temptation to "add AI disease detection" (feature already exists as 3-tier chain). **Decision:** do not train/adopt a classifier without BD field validation (I-30). Accuracy is unmeasured; domain shift (lab→field) is documented in research. **Evidence required to revisit:** labeled BD field set + per-tier benchmark vs current chain.

## M5. Yield model stays synthetic-trained and labeled
- **Problem:** RF trained on formula-generated rows. **Decision:** leave untouched (historical artifact preserved), keep `simulated`/`ndvi_estimated` labeling. Retraining on more synthetic data would only fit the generator better. **Unblocked by:** real farm records (D3).

## M6. Deterministic contradiction detection (no LLM)
- **Problem:** numeric recommendations disagree across documents. **Approach:** taxonomy extraction + unit normalization + spread rule. **Why not LLM:** auditability and safety — every flag cites chunk text; an LLM judge would blur provenance. **Limitation:** regex/taxonomy recall-bound; candidates only, expert decides.

## M7. Evaluation metrics: exact deterministic + labeled proxies (status quo kept, NDCG added)
- **Decision:** extend, don't replace. Proxies remain explicitly named `*_proxy`; no LLM-judge numbers until I-18 with pinned judge + cost display.

## Reproducibility checklist applied
Seeds where randomness exists (ablation is fully deterministic — no RNG); dataset versioned (`2026-12-08.v1`); configs snapshot in eval runs; experiment outputs date-stamped under `docs/experiments/`, historical files untouched (`backend/models/yield_model.pkl`, prior `docs/innovation/*` preserved).
