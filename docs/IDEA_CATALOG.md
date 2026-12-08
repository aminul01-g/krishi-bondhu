# Idea Catalog — Mission Six (30 ideas)

Status: **EXISTS** (already in product) · **PARTIAL** (substrate exists, experience incomplete) · **NEW6** (implemented this mission) · **FUTURE**.
Scores (0–10, order): UserValue20 · Differentiation15 · Feasibility15 · AIDepth15 · Practical15 · LongTerm10 · DataAvail5 · OpsSustain5. Machine-readable table at the end; weighted scores computed by formula in `IDEA_SELECTION_REPORT.md`.

### I-01 Evidence-quality gate + abstention for farmer answers — NEW6
- **Problem/users:** Farmers (esp. low-literacy, Bengali-first) receive fluent answers even when retrieval found nothing relevant; a flat 0.6 "confidence" hid this. **Behavior:** every answer is scored for evidence strength (source scores/count, tool success, simulated flags); weak evidence caps confidence and instructs the model to say evidence is insufficient, suggest DAE/expert, and ask only material clarifying questions (crop/district/season). Badge shown in chat. **Tech:** pure scoring module + prompt contract + SSE payload; no new deps. **Limits:** heuristic buckets across cosine/BM25/keyword scales — scores remain visible for audit.

### I-02 Photo-quality gate before disease vision — NEW6
- **Problem/users:** Farmers upload dark/blurry/tiny crop photos; models then guess. **Behavior:** Pillow/numpy assessment (size, brightness, Laplacian sharpness); unusable photos get a retake instruction and *no diagnosis*; blurry photos are analyzed with a leading warning. Raw measurements persisted with the conversation. **Limits:** heuristic thresholds for phone photos, not a learned quality model; never upgrades a guess to a diagnosis.

### I-03 NDCG@K + realistic Bengali eval set + ablation harness — NEW6
- **Problem/users:** Researchers/developers couldn't tell whether hybrid retrieval actually beats keyword for Bengali BD questions. **Behavior:** NDCG@K in metrics; 20-item dataset (bn/en/mixed/insufficient/conflicting/multi-doc/region/season); offline ablation script comparing keyword/BM25/hybrid (+dense when available) with per-category slices. **Measured:** keyword NDCG@4 0.701 > hybrid 0.680 > BM25 0.652 on starter corpus (see EXPERIMENTS.md). **Limits:** tiny corpus; reference answers need expert review.

### I-04 Knowledge-intelligence scan (contradictions + coverage gaps) — NEW6
- **Problem/users:** Curators/experts can't spot where two documents disagree on a dose or which crop topics a KB lacks. **Behavior:** extract numeric claims (crop×topic×unit-family, unit-normalized), flag ≥1.5× cross-document spreads as *review candidates with snippets*, and report missing taxonomy cells per scoped crop. Studio page + endpoint. **Limits:** region/season differences can be legitimate — hence "candidate", never verdict.

### I-05 Metadata-aware farmer retrieval, on by default
- **Problem/users:** A Rangpur Aman question can retrieve a Boro guideline. KB spine tags (crop/region/season) exist but farmer retrieval (`KB_RAG_ENABLED`, default off) doesn't filter by farmer context. **Behavior:** assemble context (district, season, active crops) → metadata-filtered hybrid retrieval with graceful widening; show applied filters in trace. **Tech:** retrieval.py already supports metadata_filter; work is orchestrator plumbing + eval items proving gain. **Status:** PARTIAL.

### I-06 Parent-child chunk retrieval
- **Problem:** Small chunks retrieve precisely but lack context; large chunks dilute. **Behavior:** index child chunks, return parent context for generation. **Gate:** only if ablation on manual-length docs shows NDCG/latency win. **Status:** FUTURE.

### I-07 Claim-level cross-document synthesis
- **Problem:** Multi-doc questions ("compare sources") get one blended paragraph. **Behavior:** answer structured by claim, each claim citing its chunk(s), disagreements called out inline. **Tech:** prompt contract + citation verification (I-21) to check each claim. **Status:** PARTIAL (multi-doc eval items exist).

### I-08 Knowledge-graph lite (crop–pest–disease–chemical–season)
- **Problem:** Multi-hop questions ("which pests hit Aman rice in Rangpur, and what's sprayed?") strain chunk retrieval. **Behavior:** extract entities/relations from KB chunks into a typed graph (SQLite/Postgres edges with chunk provenance); graph-expanded retrieval as an *additional* leg, always traceable to chunks. **Risk:** extraction errors become false relations — hence experimental, provenance-mandatory. **Status:** FUTURE (experimental).

### I-09 Voice-first guided flow for low-literacy farmers
- **Problem:** Typing Bengali is a barrier; free-form voice still demands articulation. **Behavior:** TTS-prompted sequential questions (crop → problem → photo) with big-button answers and spoken recap; hands-free loop ends in the same cited answer pipeline. **Tech:** existing STT/TTS + ChatPage states. **Status:** PARTIAL.

### I-10 Disease progression timeline from diary photos
- **Problem:** One photo diagnosis is weak; change over days is diagnostic. **Behavior:** link diary entries/photos per plot; show progression gallery + "worse/better since last photo" summaries with uncertainty. **Status:** FUTURE.

### I-11 One-tap expert escalation from any answer
- **Problem:** When evidence is weak, the right UX is a human. **Behavior:** "Ask DAE/expert" on weak-evidence answers pre-fills question+context+photo into Help flow with office routing by district. **Status:** PARTIAL (help exists; in-chat escalation doesn't).

### I-12 Feedback/eval misses → automatic knowledge-gap report
- **Problem:** Farmer thumbs-downs and eval zero-hit questions sit in separate queues. **Behavior:** nightly/job converting zero-hit questions (function exists in Slice D) + negative feedback into a curator gap report grouped by crop/topic. **Status:** PARTIAL.

### I-13 Weather-aware "Today" task prioritization
- **Problem:** Generic daily tips ignore the actual forecast. **Behavior:** rank today's tasks by forecast (rain window for spraying, heat for irrigation) + crop stage, each with source+timestamp. **Status:** PARTIAL.

### I-14 Sell/hold decision aid with storage & spoilage economics
- **Problem:** "Price went up" isn't a selling strategy. **Behavior:** combine trend forecast, storage cost, spoilage risk, cash need → staged-selling plan with assumptions shown. **Status:** PARTIAL (unified market advice exists; economics layer doesn't).

### I-15 Region/season/variety crop-calendar generator
- **Problem:** Static calendars mislead across districts. **Behavior:** generate sowing→harvest task calendars from region+season+variety+soil notes, exportable to diary tasks. **Status:** PARTIAL (rule-based planner exists).

### I-16 Soil-test → amendment plan
- **Problem:** Soil numbers without actions. **Behavior:** pH/NPK/OM → nutrient-balance amendment plan (kg/acre by source) with assumptions and "verify with lab/DAE" framing; never invents pesticide doses. **Status:** PARTIAL.

### I-17 Executable visual workflow canvas
- **Problem:** Sequential builder can't express branching workflows researchers want. **Behavior:** React Flow canvas compiling to the *same* validated graph/executor (no decorative nodes). **Status:** FUTURE — backend-ready, frontend-heavy.

### I-18 Opt-in LLM-judge evaluation
- **Problem:** Token-overlap proxies don't measure faithfulness. **Behavior:** judge-model config per workspace, pinned judge prompt/version recorded, cost shown before run; judge scores labeled as model judgments with inter-run variance. **Status:** FUTURE.

### I-19 Streaming Studio playground chat
- **Problem:** Long generations look frozen in Studio. **Behavior:** SSE endpoint streaming adapter deltas with trace parity. **Status:** FUTURE (farmer chat already streams).

### I-20 pgvector-native ranking
- **Problem:** Python-side scoring won't scale to institutional corpora. **Behavior:** SQL-side cosine/BM25 hybrid with identical-score contract tests vs current implementation. **Status:** FUTURE.

### I-21 Citation/claim verification
- **Problem:** Answers can cite chunks that don't support the claim. **Behavior:** post-generation check (entailment-lite: claim-token coverage + numeric agreement) flags unsupported sentences inline. **Status:** FUTURE (experimental; false alarms must be tunable).

### I-22 Bengali OCR for scanned advisories
- **Problem:** Many DAE/BARI advisories are scanned PDFs/images. **Behavior:** OCR stage in ingestion (Tesseract `ben` where available) with confidence + page-image provenance; graceful "OCR unavailable" state. **Status:** PARTIAL (`ocr_service.py` exists; ingestion integration thin).

### I-23 Offline district advisory packs
- **Problem:** Low-connectivity farmers need core guidance cached. **Behavior:** per-district signed content packs (top advisories + symptom guides) synced opportunistically, versioned, usable offline in PWA. **Status:** PARTIAL (offline queue exists; packs don't).

### I-24 Institution workspace templates
- **Problem:** A DAE district office shouldn't start from an empty KB. **Behavior:** one-click template (KB structure, trust levels, starter corpus, eval seed) per institution type. **Status:** FUTURE.

### I-25 Developer API + webhooks
- **Problem:** Agri-tech partners can't embed KB events. **Behavior:** API keys scoped per workspace, webhook events (document.ready, eval.completed, feedback.open) with signed payloads + retry. **Status:** FUTURE (internal API exists).

### I-26 Per-workspace cost/latency budgets
- **Problem:** One heavy playground user can burn a shared key. **Behavior:** token/cost budgets from provider-reported usage + user pricing, soft/hard limits, audit trail. **Status:** FUTURE (usage already traced).

### I-27 Query rewriting / multi-query ablation
- **Problem:** Bengali colloquial queries miss formal advisory vocabulary. **Behavior:** rewrite/multi-query behind config flag, measured on the Slice E dataset before becoming default. **Status:** PARTIAL (rewriting exists in Studio paths; unmeasured for farmer path).

### I-28 HyDE / contextual retrieval (eval-gated)
- **Problem:** Short questions under-specify retrieval. **Behavior:** hypothetical-document or context-prefix embeddings behind a flag; adopted only if ablation shows NDCG gain net of latency/cost. **Status:** FUTURE (experimental).

### I-29 Guideline version timeline & diff
- **Problem:** "The guideline changed" is invisible today. **Behavior:** same-title document versions diffed claim-by-claim; superseded recommendations marked with dates. **Status:** PARTIAL (versioning exists; diff doesn't).

### I-30 Bangladesh field-image validation set
- **Problem:** Vision models trained on PlantVillage-style lab images may fail on BD field photos; accuracy is currently *unmeasured*. **Behavior:** consented, expert-labeled BD field photo set (crop/disease/season/district metadata) used to measure — not train — tiers before any accuracy claim. **Status:** FUTURE (experimental; needs data partnership + consent design).

## Machine-readable scores

Format: `id | UserValue Differentiation Feasibility AIDepth Practical LongTerm DataOps`
```
I-01 | 10 7 9 7 10 9 8 9
I-02 | 9 6 9 5 10 8 6 9
I-03 | 7 8 10 9 8 9 9 8
I-04 | 7 9 8 8 7 8 7 8
I-05 | 9 6 7 7 9 8 7 8
I-06 | 5 5 6 8 5 7 6 7
I-07 | 7 7 6 8 6 8 6 7
I-08 | 6 10 4 10 4 9 4 5
I-09 | 10 7 6 6 9 8 6 7
I-10 | 7 7 6 7 6 8 5 7
I-11 | 8 5 8 3 9 7 8 8
I-12 | 8 7 8 6 9 8 7 8
I-13 | 8 5 7 5 8 7 7 8
I-14 | 7 6 7 6 7 7 6 7
I-15 | 8 5 7 4 8 8 7 8
I-16 | 7 5 7 5 7 7 6 7
I-17 | 5 8 5 7 5 8 8 7
I-18 | 6 7 7 8 6 8 7 6
I-19 | 5 4 8 5 8 7 8 8
I-20 | 4 5 6 8 6 9 8 7
I-21 | 7 9 5 9 5 8 6 6
I-22 | 6 6 6 6 6 7 5 6
I-23 | 8 6 5 4 7 8 6 6
I-24 | 6 6 8 3 7 8 7 8
I-25 | 5 6 7 6 6 8 7 7
I-26 | 5 5 7 5 7 8 8 7
I-27 | 6 6 7 8 6 7 7 7
I-28 | 5 8 4 9 4 7 7 6
I-29 | 6 7 7 7 6 8 6 7
I-30 | 8 8 3 7 5 9 3 5
```
