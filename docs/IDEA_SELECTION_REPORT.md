# Idea Selection Report (Mission Six)

**Scoring:** UserValue 20% · Differentiation 15% · Feasibility 15% · AIDepth 15% · PracticalUse 15% · LongTerm 10% · DataAvail 5% · OpsSustain 5%. Raw 0–10 scores per idea are in `IDEA_CATALOG.md` (machine-readable block); weighted scores below were computed from those raw scores by the stated formula (recomputable — see `INNOVATION_PROGRESS.md` for the exact command). No score was adjusted after computation.

## Full weighted ranking (30 ideas)

| Rank | Idea | Weighted | | Rank | Idea | Weighted |
|---:|---|---:|---|---:|---|---:|
| 1 | I-01 Evidence gate + abstention | 8.70 | | 16 | I-29 Guideline timeline/diff | 6.70 |
| 2 | I-03 NDCG + BN dataset + ablation | 8.40 | | 17 | I-14 Sell/hold economics | 6.65 |
| 3 | I-02 Photo-quality gate | 7.85 | | 17 | I-27 Query rewrite ablation | 6.65 |
| 4 | I-04 Knowledge intelligence scan | 7.75 | | 19 | I-16 Soil-test → amendment plan | 6.35 |
| 5 | I-05 Context-aware KB retrieval | 7.70 | | 19 | I-24 Institution templates | 6.35 |
| 6 | I-12 Feedback → gap report | 7.65 | | 19 | I-30 BD field-image val. set | 6.35 |
| 6 | I-09 Voice-first guided flow | 7.65 | | 22 | I-17 Visual workflow canvas | 6.30 |
| 8 | I-21 Citation verification | 7.00 | | 22 | I-23 Offline district packs | 6.30 |
| 9 | I-07 Claim-level synthesis | 6.90 | | 24 | I-19 Streaming playground | 6.25 |
| 10 | I-18 LLM-judge evaluation | 6.85 | | 24 | I-25 Developer API/webhooks | 6.25 |
| 10 | I-11 Expert escalation | 6.85 | | 26 | I-20 pgvector ranking | 6.20 |
| 12 | I-13 Weather-aware Today tasks | 6.80 | | 27 | I-26 Cost budgets | 6.15 |
| 13 | I-08 Knowledge-graph lite | 6.75 | | 28 | I-28 HyDE/contextual retrieval | 6.10 |
| 13 | I-15 Crop-calendar generator | 6.75 | | 29 | I-22 Bengali OCR ingestion | 6.05 |
| 15 | I-10 Progression timeline | 6.70 | | 30 | I-06 Parent-child retrieval | 5.95 |

## Selected: 5 high-priority (core — implemented this mission)

| Idea | Why it ranks | Delivered as |
|---|---|---|
| **I-01 Evidence gate + abstention (8.70)** | Highest farmer impact per unit risk: stops fluent fabrication on unanswered questions; makes confidence meaningful. | Slice A: `intelligence/evidence.py`, orchestrator caps + prompt abstention, ChatPage badge, SSE payload. Tests: `test_evidence_quality.py`. |
| **I-03 NDCG + Bengali dataset + ablation (8.40)** | Without measurement every RAG claim is opinion. Dataset + NDCG + ablation make all other AI decisions falsifiable. | Slice C+E: `mean_ndcg_at_k`, `agri_eval_bn.json` (20 items), seed endpoint, `scripts/run_retrieval_ablation.py` with recorded results. |
| **I-02 Photo-quality gate (7.85)** | Vision guesses on unusable photos are a safety issue, not a UX nicety. Cheap, deterministic, testable. | Slice B: `services/image_quality.py`, structured VisionService output, `vision_quality` in API + chat warning. |
| **I-04 Knowledge intelligence (7.75)** | Most differentiating (9/15 differentiation): cross-document contradiction *candidates* + coverage gaps with provenance — no competitor surface does this for BD corpora. | Slice D: `services/knowledge_intelligence.py`, KB endpoint, Studio page. |
| **I-05 Context-aware KB retrieval (7.70)** | Region/season-appropriate advice is an agricultural correctness issue; spine tags existed but were unused by farmer retrieval. | Slice A2: `filter_kb_ids_by_context` in orchestrator (prefer-match + graceful widening), wired into workspace-KB retrieval. |

Together these five form one coherent ecosystem — **evidence in (I-03 measurement, I-04 corpus quality), evidence through (I-05 right-context retrieval), evidence out (I-01 honest answers, I-02 honest photos)** — rather than five unrelated features.

## Selected: 3 medium-priority (next, in order)

| Idea | Rationale | Next step |
|---|---|---|
| **I-12 Feedback/eval → gap report (7.65)** | Turns existing farmer feedback into corpus fixes; `detect_question_gaps` already shipped in Slice D. | Scheduled job + curator report endpoint grouping by crop/topic. |
| **I-09 Voice-first guided flow (7.65)** | Highest user-value score (10) but depends on STT quality verification (D1). | Guided prompt states in ChatPage once a live STT provider is verified. |
| **I-07 Claim-level synthesis (6.90)** | Natural completion of I-04: contradictions found offline should be *presented* inline when answering. | Structured answer format + I-21 checker before default-on. |

## Selected: 2 experimental (evidence required before product)

| Idea | Why experimental despite rank |
|---|---|
| **I-21 Citation verification (7.00)** | High differentiation/depth but false-alarm tuning on Bengali text is unproven; needs the I-03 dataset extended with unsupported-claim cases first. |
| **I-08 Knowledge-graph lite (6.75)** | Highest novelty, lowest feasibility/data scores (4/4). Entity extraction errors create false relations; only with mandatory chunk provenance + ablation vs chunk retrieval. |

*Reserve experimental:* **I-30 BD field-image validation set** (6.35) — blocked on partnership/consent, not engineering; becomes high-priority the moment labeled field photos exist. *Watchlisted eval-gated:* I-28 HyDE, I-06 parent-child (adopt only on measured ablation wins, per `EXPERIMENTS.md` findings that hybrid did not beat keyword here).

## What was explicitly not selected and why

- **Autonomous multi-agent farming decisions** — no catalog idea proposed it; orchestrator+tools already covers the useful core with human-visible traces.
- **Visual canvas first (I-17, 6.30)** — backend executor exists; frontend cost is high and user demand unproven vs evidence infrastructure.
- **pgvector ranking (I-20)** — premature at current corpus scale; Python ranking is honest about that.
- **Anything requiring fabricated live data** (real-time prices/weather claims) — rejected at discovery filter; see `DATA_SOURCE_REGISTER.md`.
