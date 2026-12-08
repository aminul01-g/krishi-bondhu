# Agricultural Domain Audit

> Independent reassessment of Krishi Bondhu's agricultural intelligence: what is
> scientifically grounded, what is heuristic, what is simulated, and what is unknown.
> Read-only review of `backend/app/services/` (weather, market, yield, vision,
> agricultural safety), `backend/app/intelligence/`, and `backend/app/seed/system_kb.py`.
>
> **Labels:** **[Verified]** observed in code; **[Measured]** from saved evidence;
> **[Estimate]** reasoned projection; **[Recommendation]** proposed; **[Unknown]** no
> evidence, with how to measure.

## 1. Executive summary

- The system is unusually honest about data provenance for a hackathon prototype:
  weather labels its source, market prices carry `simulated`, yield flags estimated
  NDVI, and the safety guard is deterministic. **[Verified]**
- That honesty is not the same as validation. No agricultural component has been
  validated against field measurements or expert labels in this repository.
  **[Verified]**
- The strongest scientific component is the irrigation math: Hargreaves-Samani ET₀,
  FAO-56 extraterrestrial radiation, a soil-water balance, and an exact dynamic-program
  irrigation optimizer with pure unit tests. It remains a decision aid with stated
  assumptions (single crop coefficient, loam AWC, no live forecast). **[Verified]**
- The weakest claims are diagnostic: the 3-tier vision chain has no measured accuracy,
  and Tier 1 for soil/damage defaults to a generic ImageNet ViT. **[Verified]**
- The knowledge base is a 14-document curated starter corpus with no provenance,
  review status, or crop/region/season metadata. It cannot be called authoritative.
  **[Verified]**
- Chemical-advice handling exists but is post-hoc text appending, not a safety gate.
  Expert confirmation remains mandatory for high-risk decisions. **[Verified]** /
  **[Recommendation]**

## 2. Domain surface inventory

| Area | Implementation | Data reality |
|---|---|---|
| Weather | NASA POWER daily averages; Bangladesh monthly normals fallback | Real API when reachable; fallback labeled `climate_average` |
| Irrigation | Hargreaves-Samani ET₀, Kc, root-zone AWC, MAD, 7-day schedule; exact DP optimizer | Formula-based; assumptions not field-calibrated |
| Market | Live DAM adapter if configured; calibrated seasonal simulation otherwise; optional Prophet | Simulated by default, flagged |
| Yield | Random Forest on 800 synthetic rows; hybrid formula fallback | Synthetic training data; NDVI is a weather proxy |
| Vision | HF → Groq vision → rule/canned fallback | Unmeasured accuracy; generic models in two tiers |
| Safety | Regex-triggered bilingual notices; uncertainty note for images | Deterministic text post-processing |
| Knowledge | Seeded 14-doc bilingual corpus + user KBs | Curated starter content, unreviewed |
| Conversational | Orchestrator + tools + LLM synthesis | Grounded in the above data, with a confidence heuristic |

## 3. Component assessments

### 3.1 Weather and irrigation

**[Verified] facts:**

- `WeatherService.get_weather_data` calls the NASA POWER AG community endpoint for
  daily parameters (T2M_MAX, T2M_MIN, T2M, RH2M, PRECTOTCORR, solar radiation), averages
  a recent window (the code requests 5 days ago through 2 days ago), and labels the
  result `source=nasa_power`.
- If NASA is unreachable or returns fill-only values, it uses Bangladesh monthly climate
  normals (`climate_average`), converting monthly rainfall to a daily average. It does
  not present zeros as live measurements.
- ET₀ uses Hargreaves-Samani: `0.0023 × (Tmean + 17.8) × √(Tmax − Tmin) × Ra`, with Ra
  computed from latitude and day-of-year using the FAO-56 extraterrestrial-radiation
  equation (not surface solar radiation).
- Soil-water balance: `depletion = clamp(prev + ETc − rainfall, 0, AWC)`,
  `AWC = root_depth × 0.15` (loam volumetric assumption), `MAD = 50% of AWC`.
- The 7-day schedule is computed from evapotranspiration only; no rainfall forecast is
  wired, and the response says `forecast_available=False`.
- `irrigation_optimizer.py` is a separate exact dynamic program over 1 mm depletion
  states that minimises total irrigation subject to `D ≤ MAD`, optionally discounting
  forecast rain (`effective_rain_factor=0.8`). It is standard-library only and the
  README reports 19 pure tests (tests were read, not executed here).

**Assessment:**

- The equations and unit handling are defensible. The Ra correction is a real
  scientific improvement over feeding surface insolation. **[Verified]**
- A single Kc per crop (not growth-stage dependent), a single loam AWC, and no
  evaporation/runoff/groundwater terms make it a planning aid, not precision irrigation.
  **[Verified]** assumptions.
- The 7-day schedule without a forecast is conservative but can over-irrigate before
  rain. The optimizer addresses this only if rain input is supplied. **[Verified]**
- Validation against lysimeter or field data is **[Unknown]**. Measure ET₀ against a
  weather-station reference (FAO-56 Penman-Monteith) across seasons and sites; measure
  yield response to the schedule in replicated field trials before promising water
  savings.

### 3.2 Market intelligence

**[Verified] facts:**

- `market_provider.py` defines a `SimulatedProvider` (seasonal curve + stable jitter +
  haversine distances to eight named mandis) and a live DAM/AgMarkNet adapter.
- The live adapter has no public Bangladesh DAM JSON API to call: `DAM_API_BASE`
  defaults to empty, so the default path is simulated. The code says so rather than
  probing a placeholder URL.
- `MarketService.get_current_prices` returns `source`, `simulated`, and a
  `confidence_note`; Prophet is fitted on live history when ≥2 points exist, else the
  calibrated seasonal band is used.
- Pre-trained Prophet models would be loaded from `backend/models/market_<crop>.pkl`;
  the README states none ship in the repo.

**Assessment:**

- Provenance handling is good: simulated data is flagged and the intelligence tool
  propagates the flag into `simulated_data_used`. **[Verified]**
- Fitting Prophet on a handful of DAM points is statistically fragile; it can fit noise.
  **[Estimate]** / **[Recommendation]** Require a minimum history length and report
  backtest error (MAPE/MAE) before presenting a forecast as more than a trend hint.
- Base prices are hand-entered approximate 2024/25 normals, not a live official series.
  **[Verified]**
- Forecast accuracy is **[Unknown]**. Measure with rolling-origin backtests against
  stored DAM history per crop and season; report MAE/MAPE with n and dates.

### 3.3 Yield prediction

**[Verified] facts:**

- `scripts/train_yield_model.py` generates 800 synthetic rows with `seed=42` from a
  hand-written agronomic formula (`CROP_BASES`, NDVI, water, temperature, input factors,
  noise). A real CSV can be supplied via `YIELD_TRAIN_CSV`, but none is in the repo.
- Inference features: crop encoding, weather-proxy NDVI, monthly rainfall, mean
  temperature, humidity, and a constant normalized input cost (0.5).
- `get_satellite_ndvi` is a weather-derived greenness proxy, flagged
  `ndvi_estimated=True`. No satellite feed is wired.
- Output `confidence` is explicitly documented as data sufficiency, not a calibrated
  statistical confidence interval.

**Assessment:**

- A model trained on a formula-generated dataset learns that generator, not Bangladeshi
  field agronomy. It cannot be expected to generalize to real farms. **[Verified]** by
  construction; real-world error is **[Unknown]**.
- The unit is tons/bigha; local bigha definitions vary by region, which is a source of
  confusion. **[Recommendation]** State the conversion used.
- Fallback weights are hand-set heuristics. **[Verified]**
- How to measure: a held-out set of real farmer yield records (crop, district, season,
  inputs, observed yield) with temporal and geographic splits; report MAE/RMSE and
  calibration by decile. Until then, display it as an illustrative estimate only and do
  not use it for credit or insurance decisions.

### 3.4 Vision and diagnosis

**[Verified] facts:**

- Three tiers: HuggingFace Inference API → Groq vision → rule/canned fallback
  (`vision_service.py:48-77`).
- `HF_MODELS` defaults: disease = `prof-freakenstein/plantnet-disease-detection`;
  soil and damage = `google/vit-base-patch16-224`, a general ImageNet classifier, not an
  agricultural soil/damage model.
- Tier 2 uses a hard-coded Groq model id, `llama-3.2-11b-vision-preview`; model
  availability can change outside the repo's control.
- Tier 3 returns static text for disease/soil and a CV2 green-loss/texture heuristic for
  damage. A missing image path in `assess_damage` returns a "Mock Damage Assessment:
  Estimated 65%" string.
- `mark_uncertain_diagnosis` is applied in the image endpoint (`main.py:868-869`), not
  inside the vision service itself.

**Assessment:**

- Accuracy for every tier is **[Unknown]**. No labeled image set, no sensitivity,
  specificity, or calibration measurement exists. The README already says no accuracy
  has been measured.
- The design is honest about degradation but the model choices are not agriculturally
  specific in two of three tasks. **[Verified]**
- How to measure: an expert-labeled image set stratified by crop, disease class, image
  quality, and district; report per-class sensitivity/specificity with CIs, plus
  top-3 accuracy and abstention rate. Do not market diagnostic accuracy before this.

### 3.5 Safety guard

**[Verified] facts:**

- `guard_advice` appends a bilingual notice with DAE/16123 confirmation, label-dose
  warnings, PPE, pre-harvest interval, and child/animal precautions whenever the text
  matches a chemical-term regex (pesticide, fertilizer, urea, spray, dose, etc.).
- It is applied unconditionally in the farmer orchestrator and the image path; in the
  Studio playground only when an Agent is used (`playground_service.py:304-310`).
- It does not validate doses, block unsafe instructions, or check product labels. It
  appends text.

**Assessment:**

- A useful, deterministic floor: the same input always produces the notice, and it
  covers both languages. **[Verified]**
- Regex coverage is unmeasured: an answer that recommends a chemical without any listed
  term would pass unguarded; a harmless mention triggers the notice. **[Unknown]** for
  real-answer recall/precision.
- The guard cannot make a wrong dose right. High-risk advice needs expert confirmation
  before action, not only a footnote. **[Recommendation]**

### 3.6 Knowledge corpus

**[Verified] facts:**

- 14 bilingual `KnowledgeDoc` entries in `intelligence/knowledge_corpus.py` covering rice calendars, pests, fertilizer, market timing, and scheme basics.
- Fields: id, title, text, category, tags, optional url. No author, source document,
  version, review status, trust level, crop/region/season metadata, or expiry.
- Seeded into the system KB at 1000-char chunks with tags in chunk metadata.

**Assessment:** useful starter content, not an authority. Some statements are general
extension guidance; none is traceable to a cited source. For an agricultural assistant,
provenance and review status are the difference between helpful and liable.
**[Recommendation]** See `AGRICULTURAL_INTELLIGENCE_V2.md`.

### 3.7 Conversational agronomy

- The orchestrator grounds the prompt in retrieved snippets and tool summaries, then an
  LLM writes the answer. Confidence is a heuristic (`_confidence`: base 0.6, context
  +0.1, per-tool +0.05 capped, simulated capped at 0.7). It is not a calibrated
  probability. **[Verified]**
- Answers are not expert-verified diagnoses. The safety guard adds notices, but there
  is no claim-level check against the sources. **[Verified]**

## 4. Data honesty matrix

| Component | Source | Simulated/Estimated? | Validated? | User-facing label |
|---|---|---|---|---|
| Weather | NASA POWER | No (real) when reachable | Not against local stations | `source=nasa_power` |
| Weather fallback | Bangladesh monthly normals | Climatology, not live | No | `source=climate_average` |
| ET₀ / water balance | Formula over weather | Model-derived | No field calibration | Implied by inputs; assumptions not shown in chat |
| Irrigation optimizer | Exact DP | Deterministic, forecast optional | Unit-tested; not field-tested | README + docs/innovation |
| Market | DAM if configured, else seasonal simulation | Yes by default | No backtest reported | `simulated`, `confidence_note` |
| Yield | RF on synthetic data | Yes | No | `prediction_source`, `ndvi_estimated` |
| Vision | HF / Groq / heuristic | Heuristic tier clearly degraded | No | Uncertainty note on image path |
| Safety guard | Regex + fixed notices | Deterministic | Coverage unmeasured | Notice appended |
| Knowledge | Curated starter corpus | No | Not expert-reviewed | None |

## 5. Correctness and harm risks

| Risk | Severity | Evidence | Mitigation |
|---|---|---|---|
| Wrong pesticide or dose from an LLM answer | High | No dose validation; guard appends text only | Expert confirmation gate; no novel doses; cite label/DAE source |
| Misdiagnosis from image or text | High | No measured vision accuracy | Uncertainty language, expert referral, no "confirmed" claims |
| Over-trusting simulated market prices | Medium | Default is simulated; flagged | Persistent visible badge; no financial decision claims |
| Over-trusting synthetic yield | Medium | Synthetic training data | Label as illustrative; no credit/insurance use |
| Weather fallback mistaken for live | Medium | Labeled in payload, not always surfaced in chat | Surface source in every farmer answer |
| Stale scheme/credit information | Medium | Static corpus, no expiry | Add review dates and deprecation |
| Bengali terminology error | Medium | No terminology evaluation | Glossary + bilingual expert review |

## 6. Responsible handling of pesticide and chemical advice

These rules apply to every surface (farmer chat, Studio, agents, workflows, evaluations):

1. **No unverified doses.** Never invent a product dose or mixing ratio. Give a dose only
   when it comes from a retrieved authoritative label/DAE source, and cite it.
2. **Expert confirmation for high-risk decisions.** Any pesticide selection, dose,
   interval, or emergency decision must direct the user to a DAE officer or Krishi Call
   Centre 16123 before application.
3. **Minimum safe content.** Product label compliance, PPE, pre-harvest interval, child
   and animal separation, and poisoning-response guidance (seek medical care, carry the
   label) when relevant.
4. **Never diagnose with certainty.** Image-based output is an AI-assisted assessment.
5. **Escalate emergencies.** Suspected poisoning, fire, or a spreading outbreak goes to
   local authorities/emergency services, not an LLM loop.
6. **Record and audit.** High-risk interactions should be traced (already partly true in
   the orchestrator) and reviewable.
7. **Do not replace extension services.** The product is a companion to DAE, not a
   substitute.

## 7. What agricultural evaluation needs

- Expert-labeled image set (per class, with CIs).
- Expert answer rubric with crop/region/season appropriateness and Bengali terminology.
- Dose/formula correctness against an authoritative label corpus.
- Field validation for irrigation and yield before any outcome claim.
- Market forecast backtests on stored real history.
- A published trust level for every knowledge document.

See `AI_EVALUATION_STRATEGY.md` for the harness and metrics.

## 8. Priorities

1. **Safety first:** make the guard a gate for high-risk advice, not a postscript; cover
   the Studio path; add a dose-source rule. **[Recommendation]**
2. **Stop implying accuracy:** surface data source and uncertainty on every farmer
   answer; keep simulated/yield-estimate labels visible. **[Recommendation]**
3. **Measure vision before claiming it:** build the labeled image set. **[Recommendation]**
4. **Replace the starter corpus with a reviewed, provenance-tracked corpus.**
   **[Recommendation]**
5. **Validate irrigation and yield with field data before outcome claims.**
   **[Recommendation]**

## 9. Limitations of this audit

- Assessment is from source and saved evidence, not from running the system in this
  environment (no test runner installed in the project venv).
- I did not verify external model ids still exist or behave as documented; hosted
  providers change independently of this repository.
- No farmer or agronomist was interviewed. Usability and field correctness remain
  **[Unknown]** until evaluated.
