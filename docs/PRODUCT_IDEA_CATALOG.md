# Product Idea Catalog

Date: 2026-12-07 · Companion to `PRODUCT_VISION_V2.md` and `PRODUCT_PRIORITIZATION.md`.

A working catalog of product ideas, scoped to the established strategy: **farmer-first,
knowledge-spine**, five farmer loops (Ask, Today, My Farm, Market, Help/Expert), and a
Studio repositioned as agricultural knowledge operations. Community, marketplace,
traceability, sustainability and finance/credit are deferred.

## How to read the catalog

| Status | Meaning |
|---|---|
| **SHIPPED** | Exists in the repository today (code evidence cited). |
| **PARTIAL** | Some implementation exists but the loop is not complete or not trustworthy. |
| **NEXT** | Committed near-term work; belongs in the P0/P1 plan. |
| **LATER** | Worth doing after the core is excellent; needs a partner or channel. |
| **DEFERRED** | Explicitly out of scope until a stated trigger. |
| **REJECTED** | Deliberately not doing it, with a reason. |

Effort is indicative (S/M/L), not estimated in days. Every idea must earn its place by
strengthening one of the five loops or the knowledge spine.

---

## A. Ask loop

### A1. Voice-first answer mode · NEXT · M
- **Problem:** voice input exists but answers are long, formatted text for literate users.
- **Proposal:** 3-sentence spoken-style answer by default for voice-origin questions, with
  "listen" prominent and "details" expandable. Bengali voice output via the existing TTS path.
- **Evidence:** voice recording and TTS toggle in `frontend/src/pages/ChatPage.jsx`;
  orchestration returns structured results in `backend/app/intelligence/orchestrator.py`.
- **Risk:** TTS quality and data cost. Must degrade to short text.

### A2. Offline Ask queue · NEXT · M
- **Problem:** chat refuses to send offline (`ChatPage.jsx`), while emergency reports queue.
- **Proposal:** queue text and photo questions in IndexedDB, send on reconnect, show pending
  state and a clear "answered when connected" expectation.
- **Evidence:** offline guard in `ChatPage.jsx`; working IndexedDB queue in
  `frontend/src/utils/emergencyDb.js` and `frontend/src/hooks/useEmergencyQueue.js`.
- **Risk:** stale answers after reconnect; timestamp and season context must be preserved.

### A3. Photo question with quality guidance · PARTIAL · M
- **Problem:** image upload works, but a bad photo produces an unreliable answer and
  diagnosis accuracy is unmeasured.
- **Proposal:** capture checklist (leaf in focus, good light), quality warning, explicit
  uncertainty label, and an offer to ask a text question instead.
- **Evidence:** image upload in `ChatPage.jsx`; vision fallback in services; uncertainty
  messaging per `docs/independent-audit/USER_EXPERIENCE_FINDINGS.md` (BUG-18).
- **Rule:** never display a confident diagnosis without a measured basis.

### A4. "Why trust this?" answer panel · PARTIAL · S
- **Problem:** sources, confidence and simulated-data flags are produced but unevenly shown.
- **Proposal:** one expandable panel: knowledge source(s), authority, region/season match,
  live tool data with provenance, and whether any data was simulated.
- **Evidence:** `Source`, `ToolTrace`, `confidence`, `simulated_data_used` in
  `backend/app/intelligence/schemas.py` and `orchestrator.py`.
- **Why it matters:** provenance is the differentiator, not a backend detail.

### A5. Escalate to an expert · NEXT · M
- **Problem:** no path from an answer to a human when the answer is insufficient.
- **Proposal:** "ask an expert" creates a case with question, answer, sources, farmer
  district/crops and optional photo; shows status and expected response.
- **Evidence:** DAE/safety escalation is only text today (`orchestrator.py`). A legacy
  community module has an escalation queue and expert directory
  (`backend/app/models/community_models.py`), but the Ask flow does not hand a farmer's
  question and context into it, and the community page is deferred.
- **Dependency:** expert segment (S2) and organisation workflow (S3).

### A6. Cross-session memory · PARTIAL · S
- **Problem:** memory facts exist but are not transparent to the farmer.
- **Proposal:** show and let the farmer edit "what the assistant remembers about my farm".
- **Evidence:** `KnowledgeFact` assembled in `backend/app/intelligence/farmer_context.py`.

### A7. Follow-up action chips · NEXT · S
- **Proposal:** after an answer, offer loop-appropriate actions: irrigate plan, open market
  price, add to diary, call DAE, ask photo follow-up.
- **Why:** turns a chat answer into a completed task.

### A8. Answer feedback · PARTIAL · S
- **Proposal:** one-tap "useful / wrong / I need an expert", stored with the answer and
  surfaced in the Studio feedback inbox.
- **Current state:** thumbs-up/down exists in `ChatPage.jsx`, with a `FarmerFeedback`
  model and endpoints (`backend/app/api/endpoints/feedback.py`); expert routing from a
  negative rating is not yet closed.
- **Dependency:** S4.

---

## B. Today loop

### B1. Seasonal advisory card · SHIPPED · S
- **Evidence:** `DashboardPage.jsx` uses `frontend/src/utils/seasonalAdvisory.js` with an
  explicit calendar-guide source note.
- **Keep:** the honesty label. Do not turn it into a "prediction".

### B2. Weather + irrigation badge · SHIPPED · S
- **Evidence:** dashboard card; Hargreaves-Samani water balance; climate fallback labelled
  after the BUG-10 fix.
- **Next:** link the badge to the irrigation optimizer plan (`/api/water/advice`).

### B3. Plot-aware task list · NEXT · M
- **Problem:** the dashboard shows information, not the day's work for *this* plot and season.
- **Proposal:** a short task list generated from plot + crop stage + season + weather
  (irrigate, scout pests, fertiliser split, drain), each with a why and a source.
- **Evidence:** season exists (`farmer_context.py`); plot model does not.

### B4. Weekly Bengali advisory digest · NEXT · M
- **Proposal:** a short weekly card/voice message per district + crop, from reviewed
  knowledge and deterministic weather. A reason to return beyond chat.
- **Evidence:** recommended in `docs/independent-audit/PRODUCT_OPPORTUNITIES.md`.
- **Risk:** must be clearly dated and sourced, not generic.

### B5. Pest/disease early warning · LATER · L
- **Proposal:** region + season + weather risk signals from reviewed knowledge.
- **Rule:** only with validated thresholds; otherwise it is weather astrology.

---

## C. My Farm loop

### C1. Canonical plot and crop record · NEXT · M
- **Problem:** the app has profile crops, a diary, and a dealer map, but no single plot
  record that every loop reads.
- **Proposal:** multiple plots (name, area in bigha, crop, variety, planting date, soil
  notes) with edit and archive. Farm advice references "Plot 2 (Boro rice)".
- **Evidence:** profile has `crops` and `land_area_bigha` only
  (`farmer_context.py`); dashboard falls back to three default crops
  (`DashboardPage.jsx`).

### C2. Farm diary · SHIPPED · S
- **Evidence:** `frontend/src/pages/DiaryPage.jsx`; entries are read into context
  (`farmer_context.py`).
- **Next:** link entries to a plot and let the assistant cite them.

### C3. Soil record and interpretation · PARTIAL · M
- **Evidence:** `frontend/src/pages/SoilPage.jsx` exists.
- **Proposal:** store test results over time, explain in Bengali, and feed crop/fertiliser
  advice. Without a record it is a one-off calculator.

### C4. Irrigation log per plot · NEXT · S
- **Proposal:** record date/amount per plot, compare with the optimizer plan and rainfall.

### C5. Yield estimate as a labelled secondary tool · PARTIAL · S
- **Evidence:** Random Forest on 800 synthetic rows, seed 42, `ndvi_estimated` flag
  (`README.md`).
- **Decision:** keep it available with a prominent label; never a headline promise.

---

## D. Market loop

### D1. Current wholesale price · SHIPPED · S
- **Evidence:** `frontend/src/pages/MarketPage.jsx`; market tool in `tools.py`.

### D2. Price trend and 7-day forecast · SHIPPED · M
- **Evidence:** Prophet on live history when available, otherwise calibrated seasonal
  model; simulated label on the dashboard.
- **Next:** show the forecast method and confidence at the point of decision.

### D3. Sell/hold economics · SHIPPED · S
- **Evidence:** sell-now vs hold logic in `MarketPage.jsx` based on forecast direction.
- **Next:** include storage cost and spoilage risk as editable assumptions.

### D4. Net price after transport · LATER · M
- **Proposal:** compare mandi prices net of transport, time and spoilage, not gross price.
- **Evidence:** identified as an underserved need in `docs/innovation/MARKET_RESEARCH.md`.

### D5. Mandi comparison and price history · LATER · M
- **Proposal:** nearby mandi comparison where data permits; never invent prices.

---

## E. Help/Expert loop

### E1. National helpline action · SHIPPED · S
- **Evidence:** 3331 action in `EmergencyPage.jsx` / `FARMER_GUIDE_BN.md`.

### E2. Damage report with photos · SHIPPED · M
- **Evidence:** `EmergencyPage.jsx`, `postDamageReport`.

### E3. Offline emergency queue · SHIPPED · S
- **Evidence:** `frontend/src/utils/emergencyDb.js`, `hooks/useEmergencyQueue.js`.

### E4. District agriculture-office contact · SHIPPED · S
- **Evidence:** `frontend/src/data/agriOffices`, WhatsApp forwarding in `EmergencyPage.jsx`.
- **Next:** verify numbers on a schedule and show "last verified" dates.

### E5. Expert case handoff · NEXT · M
- **Proposal:** a real case object with context, assignment, status and reply; not just a
  phone number. The farmer sees "your question is with X, expected reply...".
- **Dependency:** A5, S2, S3.

### E6. DAE office locator · NEXT · S
- **Problem:** the field hub maps agro-dealers, not extension offices.
- **Proposal:** map + call + directions for DAE/upazila agriculture offices.
- **Evidence:** dealer map in `FieldHubPage.jsx`; office phone data already exists.

### E7. Expert-authored emergency guidance · LATER · M
- **Proposal:** flood, storm, hail, salinisation and pesticide-exposure first-aid guidance,
  reviewed and dated, available offline.

---

## F. Knowledge spine and Studio

### S1. Agricultural knowledge metadata schema · PARTIAL · M
- **Problem:** at first inspection KBs and documents had generic tags and free-form
  `doc_metadata` only. During this reassessment, crop tags, region, season, source
  authority and trust level appeared on knowledge bases, and review status plus reviewer
  fields on documents (`backend/app/models/platform_models.py`).
- **Proposal:** finish the model: language, publication date, valid-from/to, and use it to
  **filter farmer retrieval** by crop/region/season, not just to display labels.
- **Also:** unify the month-based Rabi/Kharif season in
  `backend/app/intelligence/farmer_context.py` with the farmer-facing Aus/Aman/Boro
  calendar used in `knowledge_corpus.py`.
- **Evidence:** `backend/app/api/endpoints/knowledge.py`; `frontend/src/pages/studio/KnowledgeBasesPage.jsx`.

### S2. Expert review workflow · PARTIAL · L
- **Proposal:** draft → in review → approved → published → retired, with comments, changes
  requested, rollback, and an immutable record of the approved version.
- **Current state:** review status, reviewer fields and a per-document review action exist
  (`knowledge.py`, `KnowledgeBaseDetailPage.jsx`), but the editorial workflow, queue and
  audit are not yet a demonstrated product.
- **Evidence:** gap documented in `docs/independent-audit/PRODUCT_STRATEGY_AUDIT.md`
  ("no expert review/approval workflow").

### S3. Reviewer attribution and audit · NEXT · S
- **Proposal:** show "reviewed by <expert>, <institution>, <date>" to studio users and,
  where appropriate, to farmers in A4.

### S4. Farmer feedback inbox · PARTIAL · M
- **Proposal:** aggregate A8 feedback by crop/region/season/answer, triage, and link to the
  knowledge item that caused it.
- **Current state:** a `FarmerFeedback` model, API endpoints and a Studio Feedback page
  exist (`platform_models.py`, `feedback.py`, `FeedbackPage.jsx`); the missing part is
  triage into content fixes and a closed-loop resolution record.

### S5. Agricultural evaluation datasets · NEXT · L
- **Proposal:** expert-labelled question → expected source/answer sets per crop and season,
  run through the existing evaluation machinery.
- **Evidence:** current baselines are small and use mock/hash or MiniLM embeddings
  (`AI_RAG_QUALITY_AUDIT.md`); no agronomy-labelled set exists.

### S6. Coverage and staleness dashboard · LATER · M
- **Proposal:** "for Boro rice in Rangpur, which topics are missing, stale, disputed or
  unreviewed?"

### S7. Publish knowledge packs to the farmer app · NEXT · M
- **Proposal:** a reviewed pack becomes the system KB the farmer assistant retrieves from;
  version and rollback visible.
- **Evidence:** system KB retrieval exists behind `KB_RAG_ENABLED`
  (`orchestrator.py`); no publishing model exists.

### S8. Source authority registry · NEXT · S
- **Proposal:** define authority levels (DAE, BARI, university, NGO, input company,
  community) and how they are displayed and weighted.
- **Rule:** weighting must be explainable, not a hidden score.

### S9. Seasonal expiry and rotation · LATER · S
- **Proposal:** knowledge valid-from/to by season; stale items are flagged, not silently used.

### S10. Organisation governance · LATER · L
- **Proposal:** org-level roles beyond owner/editor/viewer, member activity, and content
  ownership.

### S11. Keep provider/RAG infrastructure as infrastructure · SHIPPED · S
- **Evidence:** multi-provider BYOK, ingestion, retrieval, eval, traces
  (`README.md`, `docs/RAG_ARCHITECTURE.md`).
- **Decision:** retain and maintain; stop presenting it as the product's identity.

---

## G. Channels and access

| ID | Idea | Status | What it is |
|---|---|---|---|
| CH1 | SMS advisory fallback | LATER | Short reviewed price/weather/task messages for feature phones. |
| CH2 | IVR / voice-call advisory | LATER | Bengali voice menus or agent handoff; needs telecom and content partners. |
| CH3 | Intermediary mode | LATER | Shared-device lookup for DAE officers, dealers or NGO workers. |
| CH4 | Feature-phone onboarding | LATER | Registration without a smartphone; depends on CH1/CH2. |

**Trigger for G:** only after the smartphone core loops are excellent, or when a telecom/
DAE partner makes a channel viable.

---

## H. Deferred and rejected

| ID | Item | Decision | Reason / trigger to revisit |
|---|---|---|---|
| D1 | Community feed | **DEFERRED** | Not core to trusted advice; revisit only after retention is proven |
| D2 | Marketplace | **DEFERRED** | Requires liquidity, trust and logistics; not a knowledge problem |
| D3 | Traceability | **DEFERRED** | Buyer/institution demand unverified |
| D4 | Sustainability/carbon | **DEFERRED** | Needs MRV partners and verification |
| D5 | Finance/credit | **DEFERRED** | Regulated, risky, and not core to the farmer loops |
| D6 | Yield prediction as a headline | **REJECTED as headline** | Trained on synthetic data; keep as labelled tool |
| D7 | Generic LLM console positioning | **REJECTED** | Undifferentiated and contradicts the knowledge-spine thesis |
| D8 | Marketing diagnosis accuracy | **REJECTED until measured** | No labelled image evaluation exists |
| D9 | Satellite moisture as live fact | **REJECTED until wired** | No live satellite feed; the README says so |

Revisit triggers must be written into the roadmap, not left implicit.

---

## I. Shortlist for the next cycle

If only ten ideas can move: **A1, A2, A4, A5, B3, C1, E5, S1, S2, S5**. They complete the
Ask loop, give Today and My Farm a shared record, create the expert path, and build the
knowledge spine that makes the Studio meaningful. Everything else waits.

---

## Sources & confidence

| Source | Type | Confidence |
|---|---|---|
| Repository paths cited per item | Primary evidence | High for existence |
| `docs/independent-audit/*` | Prior audit | High for tested behaviour |
| Farmer needs behind each idea | Product reasoning | **Medium: unvalidated** |
| Effort sizes | Judgement | Low-medium: no team velocity data |
| Competitor context | Supplied verified list | Medium: see `COMPETITIVE_PRODUCT_ANALYSIS.md` |

No usage, adoption or willingness-to-pay number exists for any idea in this catalog. They
are hypotheses to validate, not forecasts.
