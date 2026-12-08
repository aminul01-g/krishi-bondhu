# User Segment Analysis

Date: 2026-12-07 · Companion to `INDEPENDENT_PRODUCT_RESEARCH.md`.

This document defines who Krishi Bondhu is for, what each segment needs, and what the
current product does and does not give them. It is a synthesis from repository evidence and
product reasoning. **No farmer interviews, surveys or usage telemetry were available**, so
the personas below are explicitly *archetypes*, not measured populations. No demographic
statistic is asserted.

---

## 1. Segment map

| # | Segment | Role in the product | Surface | Priority |
|---|---|---|---|---|
| S1 | Smallholder farmer | Primary user; the reason the product exists | Farmer app | **P0** |
| S2 | Agronomist / extension expert | Knowledge author and reviewer | Studio (knowledge operations) | **P0** |
| S3 | Agricultural organisation (DAE, NGO, agri-input, development) | Knowledge governor; likely buyer | Studio + farmer distribution | **P1** |
| S4 | AI builder / developer | Secondary user of the Studio | Studio | P2 |
| S5 | Internal knowledge-ops team | Runs curation and quality | Studio | P1 |
| S6 | Intermediary (DAE officer, agro-dealer, field worker) | Reaches farmers the app cannot | Farmer app + Studio | P1 |

The established product decision is that S1 is the headline and S2/S3 are the knowledge
supply chain. S4 remains supported but is no longer the product's story.

## 2. Primary segment: smallholder farmers (S1)

### 2.1 What the repository already knows about them

The farmer profile model carries `district`, `upazila`, `crops`, `land_area_bigha`,
`farming_experience_years` and `phone_number` (`backend/app/intelligence/farmer_context.py`).
Crop aliases cover rice, wheat, potato, mango, jute, onion, tomato, brinjal, chili, maize
and cabbage in Bengali and English (`backend/app/intelligence/tools.py`). The app is
bilingual with Bengali as the i18n fallback (`frontend/src/utils/i18n.js`) and mobile-first
with five bottom tabs (`Navigation.jsx`).

That tells us the product was designed for a multi-crop, multi-district, Bengali-speaking
smallholder. It does **not** tell us the farmer's age, income, device, literacy or
willingness to pay. Those remain unverified.

### 2.2 Farmer archetypes

These are design targets, not statistical clusters.

**F1. The smartphone-capable smallholder.**
- Context: has an Android phone, intermittent mobile data, grows 1–3 crops on a few plots.
- Jobs: diagnose a problem, decide irrigation, check market price, keep expense records.
- Current support: strong. Chat, dashboard, market, diary, emergency all exist.
- Main friction: long answers, no offline Ask, no plot record that unifies the app.
- Design implication: this is the beachhead. Make Ask excellent for this user first.

**F2. The voice-first, low-literacy farmer.**
- Context: can speak Bengali comfortably but reads slowly or not at all; uses voice notes.
- Jobs: ask by voice, hear the answer, get one clear action.
- Current support: partial. Voice input and TTS exist in `ChatPage.jsx`, but the answer is
  formatted as long text and the navigation is text/emoji-based.
- Main friction: output is written for literate users; no short spoken answer mode.
- Design implication: voice in **and** out, 3-sentence answer mode, icon-first navigation.

**F3. The feature-phone farmer.**
- Context: no smartphone or data plan; can receive a call or SMS.
- Jobs: same agricultural questions, different channel.
- Current support: none. The product is a React PWA.
- Main friction: the entire delivery model excludes this user.
- Design implication: IVR/SMS/voice-call channel in a later horizon, or reach through F5.

**F4. The homestead / kitchen-garden grower.**
- Context: vegetables, fruit trees and small livestock around the home; crop mix differs
  from field rice.
- Jobs: pest identification, safe input use, household food security.
- Current support: partial. Crop aliases include several vegetables; the seeded corpus is
  rice- and field-crop-heavy (`knowledge_corpus.py`).
- Design implication: knowledge coverage must expand beyond rice before claiming this user.

**F5. The intermediary (DAE officer, agro-dealer, NGO field worker).**
- Context: trusted by farmers, often the real channel for advice and inputs.
- Jobs: answer many farmers quickly; know what is official; escalate.
- Current support: the field hub maps agro-dealers (`FieldHubPage.jsx`), and the emergency
  page looks up district agriculture-office phones (`EmergencyPage.jsx`).
- Design implication: give this user a farmer-context view and a case handoff, not just a map.

### 2.3 Constraints that cut across all farmer archetypes

| Constraint | Evidence | Design response |
|---|---|---|
| Intermittent connectivity | Offline guard in `ChatPage.jsx`; IndexedDB emergency queue (`utils/emergencyDb.js`) | Queue Ask and photo questions; show stale-data provenance |
| Bengali language | i18n fallback `bn`; Bengali-script detection in `orchestrator.py` | Bengali-first answers, terminology review by experts |
| Low literacy | Voice input/TTS present | Short spoken answers, read-aloud prominence, icon navigation |
| Trust in experts | Safety guard and DAE-confirmation notes in `orchestrator.py` | Show source, authority and review status; offer expert escalation |
| Seasonal risk | Season derived from month in `farmer_context.py` | Crop × season × region filtering, not generic advice |
| Cost sensitivity | No data in repo | Do not assume willingness to pay; test it |

## 3. Primary Studio segment: agronomists and extension experts (S2)

**Who:** DAE extension officers, plant-protection specialists, NGO agronomists, university
researchers, input-company technical staff.

**Jobs to be done:**
1. Turn official advisories and field experience into reusable knowledge.
2. Review and correct what the assistant says.
3. Know which answer version is authoritative for a region and season.
4. See where farmers got confused or harmed by an answer.

**Current support (repo):** workspaces with owner/editor/viewer roles, knowledge-base
upload and ingestion, chunking controls, retrieval inspection, evaluation metrics and
traces (`README.md`, `StudioLayout.jsx`, `platform_models.py`). Documents carry
`source_type`, `source_url` and free-form `doc_metadata`.

**Gaps:**
- Agricultural metadata and review status are only just being added to the data model;
  the workflow around them is not yet proven.
- No complete draft → review → approved → published workflow with rollback.
- Reviewer attribution exists as fields; an audit trail of who approved what is not yet a
  demonstrated operating process.
- A farmer-feedback inbox has appeared in the Studio, but triage into content fixes is not
  yet established.
- Evaluation is retrieval-metric oriented, not expert-agronomy oriented.

**Design implication:** the Studio must feel like an editorial system, not an LLM console.
The expert's reputation should be attached to the knowledge they approve.

## 4. Organisation segment: agricultural institutions (S3)

**Who:** DAE offices, NGOs, development programmes, agri-input companies, research
institutions, farmer cooperatives.

**Jobs to be done:**
1. Distribute trusted, region-specific advice to many farmers.
2. Govern who can publish, and prove the source of an advisory.
3. Measure whether the advice is used, understood and correct.
4. Integrate with an existing extension programme rather than replace it.

**Current support:** multi-workspace isolation and role-based access exist, but there is
no organisation administration, no publishing/distribution model, no usage-per-member
analytics and no review workflow (`docs/independent-audit/PRODUCT_STRATEGY_AUDIT.md`).

**Why they may pay (hypothesis, unvalidated):** they own advisory content and extension
channels, and would pay for governance, evaluation and distribution rather than for another
chatbot. Willingness to pay is unverified.

## 5. Secondary segment: AI builders (S4)

**Who:** developers, researchers and tinkerers who use the Studio's providers, RAG
playground, evaluation and traces.

**Current support:** the strongest audience fit today per the product-strategy audit. Real
multi-provider BYOK, ingestion, hybrid retrieval, inspector, traces and deterministic eval
exist. Gaps include no API tokens for programmatic access, no streaming in the playground,
no reranker provider and no LLM-judge evaluation.

**Decision:** keep the Studio functional for S4, but stop presenting generic AI tooling as
the product's headline. S4 is a beneficiary of the knowledge-operations build, not its
justification.

## 6. Internal segment: knowledge-ops team (S5)

**Who:** the people who curate seed knowledge, maintain the agricultural taxonomy, run
evaluations, triage farmer feedback and coordinate expert review.

**Jobs:** keep the knowledge spine accurate, versioned, attributed and current by season and
region; decide what the assistant is allowed to say.

**Current support:** none as a distinct workflow. This role exists implicitly across the
corpus (`knowledge_corpus.py`), the system KB seed and the evaluation pages.

**Design implication:** the Studio needs an operations view ("what is stale, unreviewed,
disputed or missing for this crop/region/season?"), not only a document list.

## 7. Anti-personas (explicitly not the target now)

- **Commodity traders and buyers** → marketplace is deferred.
- **Consumers seeking traceability** → deferred.
- **Carbon-credit or finance buyers** → deferred.
- **Generic AI hobbyists** → supported as Studio users, but not the product's reason to exist.
- **Anyone seeking a social feed** → community is deferred.

Naming these prevents scope creep: the product is not a platform for every agricultural
transaction.

## 8. Segment prioritisation

Scored qualitatively (1–5) from product reasoning, not measured data.

| Segment | Need intensity | Reachability today | Strategic fit | Evidence confidence | Priority |
|---|---|---|---|---|---|
| S1 smallholder farmer | 5 | 3 (smartphone only) | 5 | 2 | **P0** |
| S2 agronomist/expert | 4 | 3 | 5 | 2 | **P0** |
| S5 knowledge ops (internal) | 5 | 5 | 5 | 4 | **P0** |
| S3 agricultural organisation | 4 | 2 | 5 | 1 | P1 |
| S6 intermediary | 4 | 3 | 4 | 1 | P1 |
| S4 AI builder | 3 | 5 | 2 | 3 | P2 |

The ranking is a bet, not a measurement. It should be revisited once there is interview or
usage evidence.

## 9. Implications for the product

1. **Design Ask for F1 and F2 simultaneously**: text and voice output, short answers,
   citations, offline queue.
2. **Do not claim to serve F3 until a non-smartphone channel exists.** Say so honestly.
3. **Build the expert workflow early.** Without S2/S3 contribution the "knowledge spine" is
   only the seed corpus.
4. **Treat S5 as a real internal user**: the knowledge-ops dashboard is a product surface.
5. **Keep S4 working but stop optimising for them.**
6. **Validate willingness to pay with S1 and S3 separately.** They are different business
   models: consumer utility vs institutional knowledge infrastructure.
7. **Instrument segment-specific behaviour** (device, language, loop, escalation) before
   scaling any loop.

---

## Sources & confidence

| Claim type | Source | Confidence |
|---|---|---|
| Profile fields, crop aliases, i18n fallback, surfaces | Repository code (paths cited inline) | High |
| Existing Studio capabilities and gaps | `README.md`, `docs/independent-audit/*` | High |
| Farmer/segment needs and archetypes | Product reasoning from the above | **Medium: unvalidated by primary research** |
| Willingness to pay, segment sizes, device/literacy distribution | None | **Unverified; deliberately not estimated** |
| Competitor context | Provided verified competitor list; see `COMPETITIVE_PRODUCT_ANALYSIS.md` | Medium |
