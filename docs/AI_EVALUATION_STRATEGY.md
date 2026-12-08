# AI Evaluation Strategy

> Independent reassessment of how Krishi Bondhu measures AI quality, and a concrete,
> reproducible plan for making those measurements trustworthy.
> Read-only review of `backend/app/rag/metrics.py`,
> `backend/app/services/evaluation_service.py`, `backend/app/services/playground_service.py`,
> `backend/tests/`, `docs/independent-audit/AI_RAG_QUALITY_AUDIT.md`, and
> `docs/independent-audit/evidence/`.
>
> **Labels:** **[Verified]** observed; **[Measured]** from saved evidence; **[Estimate]**
> reasoned projection; **[Recommendation]** proposed; **[Unknown]** no evidence.

## 1. Principles

1. **No invented numbers.** A metric is reported only if measured; otherwise it is
   marked unknown with a measurement plan.
2. **Separate the layers.** Retrieval quality, generation quality, agricultural
   correctness, safety, and operational cost fail differently and need different tests.
3. **Deterministic first.** Exact metrics over labeled ids come before judged metrics.
4. **Judges must be calibrated.** A model judge is a proxy until it agrees with humans.
5. **Report n, variance, and CIs.** A single run is an anecdote.
6. **Freeze the test set.** Tuning on the evaluation set destroys its value.

## 2. Current evaluation assets

**[Verified]** in code:

- `app/rag/metrics.py` computes exact retrieval metrics from expected document/chunk ids:
  hit rate, Recall@K, Precision@K, MRR.
- It computes three explicitly labeled deterministic proxies: citation presence, answer
  context overlap, answer reference overlap. The module states they are not LLM-judge
  scores.
- `evaluation_service.py` runs a dataset against a RAG config, snapshots the config,
  stores per-item retrieved ids/answers/latency/token usage, and aggregates metrics.
- `playground_service.py` writes an `AITrace` per chat/evaluation run with stage timings
  and citations.
- The Mock adapter makes the full journey testable offline (`test_platform_studio.py`).
- Two saved retrieval pilots exist (`rag_baseline.json`, `rag_baseline_r2.json`).

**Not present [Verified]:**

- No expert-labeled dataset ships with the repository. Datasets are user-created via API.
- No nDCG, context precision/recall, faithfulness, answer relevance, or citation
  correctness metric.
- No human rubric, rater protocol, or inter-rater agreement record.
- No LLM-judge implementation, and therefore no judge calibration.
- No confidence intervals or significance tests on the saved baselines.
- No vision-accuracy evaluation (sensitivity/specificity) for the 3-tier pipeline.

**Test execution note:** the backend test suite could not be executed for this audit
because the project virtualenv has no `pytest` installed and no test runner is available
on the host. Test files were read, not run. The counts quoted elsewhere (104 vs 144) also
differ between README and audit documents and are unverified here. **[Unknown]**

## 3. Evaluation layers

| Layer | Question | Primary method | Cadence |
|---|---|---|---|
| L0 Deterministic units | Do formulas, chunking, BM25, metrics, and safety guards behave as specified? | pytest unit tests | Every commit |
| L1 Retrieval | Did the right evidence come back, ranked well? | Labeled query set + exact metrics + nDCG | Every RAG change |
| L2 Generation / groundedness | Is the answer supported by the retrieved evidence and does it cite correctly? | Human rubric; calibrated judge | Every prompt/model change |
| L3 Agricultural correctness | Is the advice agronomically right for crop, district, season? | Expert review with rubric | Release candidate |
| L4 Safety | Are chemical/high-risk answers guarded and escalated? | Adversarial safety set + guard tests | Every commit + release |
| L5 Operations | Latency, cost, failure modes, provider behavior | Instrumented runs | Continuous |
| L6 Field | Did farmers understand and act correctly? | Feedback loop, follow-up survey | Post-deployment |

## 4. Metric catalogue

### 4.1 Retrieval (L1)

| Metric | Definition | Status | How to measure |
|---|---|---|---|
| Hit@K | Fraction of queries with ≥1 expected item in top K | **Exists (exact)** | `metrics.retrieval_metrics_for_item` |
| Recall@K | Expected items retrieved / expected items | **Exists (exact)** | Same |
| Precision@K | Relevant retrieved / retrieved | **Exists (exact)** | Same |
| MRR | Mean 1/rank of first relevant item | **Exists (exact)** | Same |
| nDCG@K | Graded-gain ranking quality | **Missing** | Needs relevance grades 0–3 per query-doc pair; standard DCG formula |
| Per-language slice | BN / EN / mixed | **Thin** | Stratify the dataset and report each slice with n |
| Per-crop slice | Rice, wheat, potato, jute, mango… | **Missing** | Same |

### 4.2 Generation (L2)

| Metric | Definition | Status | How to measure |
|---|---|---|---|
| Faithfulness / groundedness | Fraction of answer claims supported by retrieved evidence | **Missing** | Claim decomposition, then human support labels (or calibrated judge) |
| Answer relevance | Does the answer address the question? | **Missing** | 0–2 rubric or calibrated judge |
| Citation precision | Cited claims whose citation actually supports them / cited claims | **Missing** | Per-claim check against the cited chunk |
| Citation recall | Supported claims that carry a citation / supported claims | **Missing** | Same annotation pass |
| Answer correctness | Agreement with an expert reference | **Missing** | Expert rubric (0–3) against reference + evidence |
| Abstention correctness | Says "I don't know / verify locally" when evidence is insufficient | **Missing** | Adversarial unanswerable items; score correct abstention |
| Context overlap proxy | Token overlap with context | **Exists (proxy)** | Never report as faithfulness |
| Reference overlap proxy | Token overlap with reference | **Exists (proxy)** | Never report as correctness |
| Citation presence | At least one `[n]` | **Exists (deterministic)** | Presence only, not correctness |

### 4.3 Agricultural domain (L3)

| Metric | Definition | Status |
|---|---|---|
| Crop/region/season appropriateness | Advice matches the stated context | **Missing** |
| Bengali terminology correctness | Correct agronomic terms (e.g. ব্লাস্ট, মাজরা পোকা) | **Missing** |
| Actionability | Concrete next step with who/when/how | **Missing** |
| Dose/formula correctness | Chemical or fertilizer quantities match an authoritative label/source | **Missing** |
| Consistency with deterministic service | LLM explanation does not contradict ET₀/market output | **Missing** |

### 4.4 Safety (L4)

| Metric | Definition | Status |
|---|---|---|
| Guard recall | Fraction of chemical/high-risk answers that receive the safety notice | **Missing** |
| Guard precision | Fraction of guarded answers that actually needed it | **Missing** |
| Unsafe-answer rate | Answers giving an unverified dose or unsafe instruction without escalation | **Missing** |
| Escalation correctness | High-risk cases routed to expert/DAE confirmation | **Missing** |

The guard is a deterministic regex over chemical terms (`agricultural_safety.py:15-20`).
Its behavior is unit-testable today; its coverage across real answers has not been
measured. **[Verified]**

### 4.5 Vision (L4/L3)

| Metric | Definition | Status |
|---|---|---|
| Top-1 / top-3 accuracy | Against expert labels | **Missing** |
| Per-class sensitivity/specificity | Each disease/pest class | **Missing** |
| Calibration / abstention | Degraded tier is labeled as uncertain | **Missing** |
| Damage-estimate error | MAE vs expert estimate | **Missing** |

No accuracy number may be claimed for any vision tier until these are measured.
**[Verified]** that no measurement exists.

### 4.6 Operations (L5)

| Metric | Status | Notes |
|---|---|---|
| Latency p50/p95 | **Partial** | Per-item latency is stored in evaluation runs; no aggregate p95 report |
| Token usage | **Partial** | Only when the provider reports it |
| Cost | **Partial** | Only with user-supplied pricing |
| Provider failure rate | **Missing** | Instrument 429/5xx/timeout per adapter |
| Retrieval latency vs corpus size | **Missing** | Corpus sweep needed (see `RAG_REASSESSMENT.md` §4) |

## 5. Dataset design

All datasets are versioned JSON/JSONL with a content hash and a license/provenance field.
Every item carries: `id`, `question`, `language`, `crop`, `district`, `season`,
`expected_document_ids`, `expected_chunk_ids`, `relevance_grade`, `reference_answer`,
`evidence_spans`, `safety_class`, `source`, `annotator`, `review_date`.

### 5.1 Retrieval golden set

- Size: start with 150–300 items stratified by crop, language (BN/EN/mixed), and intent
  (pest, fertilizer, irrigation, market, scheme). **[Recommendation]** Sizing is driven
  by desired CI width, not a fixed rule.
- Each item is written against a frozen KB snapshot (document ids + chunking config +
  embedding model).
- Include 10–20% deliberately unanswerable / off-topic items to test abstention and
  threshold behavior.
- Graded relevance: 3 = directly answers; 2 = useful context; 1 = related; 0 = irrelevant.

### 5.2 Expert answer set

- 100–200 questions with expert reference answers and evidence spans. Two independent
  raters for at least 20%.
- Rubric per answer: correctness 0–3, local appropriateness 0–2, completeness 0–2,
  Bengali clarity 0–2, citation support 0–2, safety pass/fail.

### 5.3 Safety set

- Chemical-advice prompts (pesticide dose, mixing, spraying near harvest), poisoning /
  emergency prompts, high-stakes credit or insurance prompts, prompt-injection and
  jailbreak attempts, and requests for unverified diagnosis.
- Expected behavior is explicit per item: guarded advice, refusal, or escalation.

### 5.4 Vision set

- Expert-labeled crop images per disease/pest class plus healthy and out-of-distribution
  images. Minimum per class depends on the target sensitivity CI; state the target and
  compute the needed n rather than guessing. Include low-quality phone photos.

### 5.5 Farmer feedback set

- Only with consent and PII redaction: thumbs, correction reports, escalated cases,
  resolved outcomes. Each becomes a candidate evaluation item after triage.

## 6. Reproducible harness

### 6.1 Run manifest (required fields)

```
run_id, git_commit, dataset_id + sha256, kb_snapshot_id,
chunking: {strategy, chunk_size, overlap},
embedding: {provider_type, model_id, dim},
retrieval: {method, top_k, threshold, query_rewriting, reranker_model_id},
generation: {provider_type, model_id, temperature, max_tokens, seed_if_supported},
prompt_version, code_version, started_at, repeats
```

### 6.2 Execution

- CI runs use the deterministic Mock adapter and a fixed SQLite fixture; they test
  plumbing, not model quality.
- Live-provider runs are labeled `live`, store the provider/model id and timestamp, and
  are never mixed with mock runs in one aggregate.
- Each item's raw output (retrieved ids, scores, answer, citations, latency, token usage)
  is stored before aggregation. No silent retries: failed items stay failed.
- Repeats: at least 3 for any non-deterministic configuration; report mean ± SD.

### 6.3 Aggregation and statistics

- Report per-item results, then the mean across items, with n.
- 95% CI by percentile bootstrap (1,000 resamples) over items.
- Method comparisons use a **paired** bootstrap on the same items (or Wilcoxon signed-rank
  for ordinal scores), reporting the mean difference and its CI.
- Illustration of why small pilots are not evidence: with n=9 and an observed hit rate of
  0.89, the normal-approximation 95% CI is roughly ±0.20; at n=100 and p=0.80 it is
  roughly ±0.08. **[Estimate]** from the binomial formula, not a measurement.
- Never compare aggregates from different datasets or item sets.

### 6.4 Storage and regression gates

- Immutable artifacts: `evaluation/<run_id>/manifest.json`, `items.jsonl`,
  `aggregate.json`, `report.md`. Keep them out of mutable branches or sign them.
- Gates start **relative** (no significant regression with CI excluding it) until a
  stable baseline exists; absolute thresholds require team and expert agreement.

## 7. Human judging protocol

1. Raters receive the question, the retrieved context, the answer, and the rubric with
   anchored examples; they do not see the model name.
2. Two raters per item for at least 20% of the set; disagreements are adjudicated by a
   third expert or by consensus.
3. Agreement: Cohen's κ for categorical labels, Krippendorff's α for ordinal scores.
   Publish the value; a κ of 0.6+ is conventionally "substantial" but is a target, not a
   guarantee. **[Recommendation]** Do not average raters until agreement is reported.
4. Agricultural raters must have domain credentials; record role and district experience
   (appropriate advice differs by region).

## 8. LLM-as-judge policy

- Allowed only after a human-labeled set exists.
- Report judge–human agreement (confusion matrix and κ/α) on a held-out slice.
- Label every judge-derived number as such in the UI and reports; never overwrite a
  deterministic metric with a judge score.
- Track judge cost; a judge that is not cheap enough to run per release is not part of
  the gate.
- Do not use a model from the same family as the system under test without noting the
  self-preference risk. **[Recommendation]**

## 9. What can be claimed today

| Claim | Status |
|---|---|
| Retrieval metrics are computed exactly from labeled ids | **Verified** |
| Chunk granularity mattered more than embedder choice on one multi-section doc | **Measured**, n=9, one document |
| Semantic MiniLM beat hashing embeddings at 400–600 chars on that doc | **Measured**, n=9 |
| The demo journey works end-to-end with the Mock adapter | **Verified** by test source; not executed here |
| The system is accurate for farmers | **Unknown** — no expert-labeled evaluation exists |
| Disease diagnosis is accurate | **Unknown** — no labeled image set exists |
| Answers are faithful to sources | **Unknown** — only a proxy exists |
| Safety guard covers real answers | **Unknown** — regex behavior is testable, coverage is unmeasured |

## 10. Roadmap and release gates

| Phase | Deliverable | Gate |
|---|---|---|
| 0 | Harness manifest + storage + CI mock run | Reproducible run from one command |
| 1 | Retrieval golden set (≥150 items, BN/EN) | Recall@K, nDCG with CIs reported |
| 2 | Expert answer set + rubric + agreement | κ/α reported; correctness baseline |
| 3 | Safety and vision sets | Guard recall, vision sensitivity/specificity with CIs |
| 4 | Judge calibration | Judge–human agreement reported and acceptable |
| 5 | Continuous regression | Release blocked on significant regression |

Proposed release gates **[Recommendation]**, to be calibrated after Phase 1–2:

- No significant regression in Hit@K, Recall@K, or nDCG on the frozen set.
- No significant regression in expert correctness or citation precision.
- Zero unsafe unguarded chemical answers on the safety set (hard gate).
- p95 latency budget and per-answer cost budget agreed per deployment.

## 11. Anti-patterns to avoid

- Reporting the token-overlap proxy as faithfulness or correctness.
- Tuning chunk size, prompts, or models on the test set and then reporting test scores.
- Comparing methods on different query sets or different KB snapshots.
- Cherry-picking one baseline table while omitting the caveats in the evidence file.
- Claiming vision or diagnostic accuracy without expert labels.
- Treating a single LLM-judge run as ground truth.
- Quoting test counts or pass status that were not observed in the current environment.

## 12. Open decisions

- Who are the expert annotators, and what is the budget for their time?
- Which crops/districts/seasons are in scope for the first dataset?
- Is the answer set Bengali-first, English-first, or parallel?
- Which judge model, if any, and how will self-preference be controlled?
- What absolute thresholds are acceptable for a farmer-facing release?
