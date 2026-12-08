# Product Prioritization

Date: 2026-12-07 · Companion to `PRODUCT_IDEA_CATALOG.md` and `PRODUCT_VISION_V2.md`.

This document decides what Krishi Bondhu builds next, what waits, and what is explicitly
not built. It uses the established strategy: farmer-first, knowledge-spine, five farmer
loops, Studio as agricultural knowledge operations.

---

## 1. Prioritization framework

Each candidate is judged on five criteria, scored 1–5 qualitatively. Scores are product
judgement, not measurements.

| Criterion | Question |
|---|---|
| **Loop value** | Does it complete one of the five farmer loops or reduce a real failure? |
| **Spine leverage** | Does it improve the quality, provenance or governance of knowledge? |
| **Evidence confidence** | How well is the need grounded in the repo, audits or verified research? |
| **Effort (inverse)** | How much design, engineering and partner work does it need? |
| **Risk** | Does it create trust, safety, legal or maintenance risk? (5 = lowest risk) |

Tie-breakers, in order: (1) farmer trust, (2) knowledge governance, (3) reversible over
irreversible, (4) cheap and independent over large and coupled.

## 2. Constraints

- **Capacity is real.** Without team-size data in the repo, this plan assumes a small team
  and caps P0 at eight workstreams. If capacity is lower, cut from the bottom of P1, never
  from the P0 quality gates.
- **No new Studio modules** until the farmer loops and the knowledge spine are coherent.
- **No deferred domains** (community, marketplace, traceability, sustainability, finance).
- **No accuracy claims** without a labelled evaluation.
- **Every agronomic answer** must trace to a reviewed source or be labelled general AI.

## 3. P0: do now

These items make the product coherent. They are not all farmer-facing, but each unlocks a
loop or the spine.

| Rank | ID | Item | Loop / spine | Why now | Depends on |
|---|---|---|---|---|---|
| 1 | **S1** | Agricultural metadata schema (started) | Spine | Every knowledge item needs crop/region/season/source/authority/review status, and retrieval must filter by them. Without it the Studio is generic. | — |
| 2 | **C1** | Canonical plot and crop record | My Farm | Every other loop needs a plot to be specific. | — |
| 3 | **A1** | Voice-first answer mode | Ask | Voice input exists; voice output is the accessibility gap. | A4 copy |
| 4 | **A2** | Offline Ask queue | Ask | Rural connectivity; emergency queue proves the pattern. | C1 (optional context) |
| 5 | **A4** | "Why trust this?" panel | Ask | Provenance is the differentiator; fields already exist. | S1 for authority labels |
| 6 | **S2** | Expert review workflow (started) | Spine | The knowledge spine needs an editorial workflow, not just a status column. | S1, S3 |
| 7 | **S5** | Agricultural evaluation datasets | Spine | No expert-labelled quality measure exists. | S1, S2 |
| 8 | **A8 → S4** | Answer feedback + feedback triage | Ask + spine | Closes the loop from farmer to knowledge owner. | A8 UI, S1 |

**P0 definition of done:** a farmer can ask by voice offline, receive a short spoken Bengali
answer with a visible trust panel, and the answer's knowledge source has an owner, review
status and an evaluation record. An expert can review and publish an item, and see farmer
feedback on it.

## 4. P1: next

| Rank | ID | Item | Why | Depends on |
|---|---|---|---|---|
| 9 | **B3** | Plot-aware task list | Turns Today from widgets into a daily reason to return. | C1, S7 |
| 10 | **A5 / E5** | Expert escalation case | The Help loop's real promise; differentiates from diagnosis apps. | S2, S3, org partner |
| 11 | **S7** | Publish reviewed knowledge packs | Connects Studio work to farmer answers. | S1, S2 |
| 12 | **S3** | Reviewer attribution and audit | Trust in the spine; needed for institutional partners. | S2 |
| 13 | **B4** | Weekly Bengali advisory digest | Retention hook grounded in reviewed knowledge. | S7 |
| 14 | **C3** | Soil record over time | Makes soil advice specific rather than a one-off calculator. | C1 |
| 15 | **E6** | DAE office locator | Cheap, high-trust, complements the official network. | Office data verification |
| 16 | **S8** | Source authority registry | Makes provenance meaningful and consistent. | S1 |
| 17 | **D2b** | Forecast provenance at the point of decision | Honest market advice. | Market data |
| 18 | **C4** | Irrigation log per plot | Learns from what the farmer actually did. | C1 |

## 5. P2: later

- **D4** Net price after transport and **D5** mandi comparison, when reliable price data exists.
- **B5** Pest/disease early warning, only with validated thresholds.
- **S6** Coverage/staleness dashboard.
- **S9** Seasonal knowledge expiry.
- **S10** Organisation governance beyond owner/editor/viewer.
- **G/CH1–CH4** SMS, IVR, intermediary mode, feature-phone onboarding: strategic but dependent on telecom/DAE partners and on the core being excellent.

## 6. Deferred (do not build now)

| Item | Trigger to revisit |
|---|---|
| Community | Retention is proven and farmer demand for peer exchange is measured |
| Marketplace | A trusted buyer network and logistics partner exist |
| Traceability | A buyer or export requirement is verified |
| Sustainability / carbon | An MRV partner and verified methodology exist |
| Finance / credit | A regulated partner and a validated risk model exist |
| Generic Studio expansion (rerankers, LLM-judge as headline, more pages) | Only as infrastructure needs, never as the product story |

The deferred pages currently exist in the codebase. Product decision: remove them from the
farmer navigation or hide them; do not keep polishing them.

## 7. Sequencing rationale

The dependency chain is deliberate:

```
S1 metadata ─┬─> S2 review ─> S3 attribution ─> S7 publish ─> B3/B4 farmer answers
             └─> S5 evaluation ─> quality claims

C1 plots ─┬─> B3 task list
          ├─> C3 soil record
          └─> C4 irrigation log

A4 trust panel ─┬─> A1 voice answer
                └─> A8 feedback ─> S4 inbox
```

Doing A1 before S1 would produce beautiful voice answers with no authority behind them.
Doing S2 before S1 would build a review workflow for unlabelled documents. The order
matters.

## 8. What "done" means: quality gates

Every P0/P1 item must satisfy the applicable gates before it is called complete.

**Farmer-facing**
- [ ] Bengali-first copy, reviewed by a native speaker; no English leakage.
- [ ] Works at a 390 px viewport and on a low-end Android profile.
- [ ] Empty, loading, offline, error and permission-denied states handled.
- [ ] Any data shown carries a provenance label (live / computed / estimated / reviewed).
- [ ] Any agronomic claim traces to a reviewed source or is labelled general AI.
- [ ] Escalation or help is reachable from the result.

**Knowledge/Studio**
- [ ] Metadata complete (crop, region, season, source, authority, status).
- [ ] Review action recorded with reviewer, date and version.
- [ ] Evaluation or retrieval evidence exists for the changed behaviour.
- [ ] Access is workspace-scoped; no cross-workspace leakage.
- [ ] No secrets or raw provider keys in UI, logs or traces.

**Both**
- [ ] A telemetry event is defined so the next prioritization round has data.
- [ ] A regression test covers the failure the item exists to prevent.
- [ ] Documentation updated (this file set or `docs/`).

## 9. Explicitly not prioritized

- A rebrand of the Studio's visual identity before the knowledge workflow exists.
- More provider integrations (the existing set already exceeds farmer needs).
- Rerankers, streaming and LLM-judge evaluation in the Studio before the spine exists.
- Yield prediction improvements; the training data is synthetic.
- Diagnosis accuracy marketing; the labelled set does not exist.
- Microservices, queue infrastructure or vector-database sprawl; the modular monolith is
  the right shape at this scale (`docs/independent-audit/ARCHITECTURE_AUDIT.md`).

## 10. Risks and triggers

| Risk | Early signal | Response |
|---|---|---|
| Experts/institutions do not contribute | No reviewed items after outreach | Narrow to a design-partner pack; make review very cheap; consider paid expert curation |
| Farmers do not return | Weekly loop usage flat | Re-interview; shift weight to Today/market; reconsider channel |
| Voice quality is poor in Bengali | High retry rate after TTS | Fall back to short text + read-aloud; evaluate TTS vendors |
| Connectivity assumptions are wrong | High offline-queue rate | Accelerate SMS/IVR exploration |
| Diagnosis competitor becomes table stakes | Market feature parity | Emphasise provenance, escalation and knowledge ops |
| Studio drifts back to generic AI | New modules without ag metadata | Enforce the S1 gate in review; product owner sign-off required |
| Name confusion | Support/partner reports | Rename or add a strong descriptor; verify trademark early |

## 11. Allocation heuristic

For the next cycle, a defensible split is:

- **~50% farmer loops** (Ask, Today, My Farm, Help)
- **~35% knowledge spine** (metadata, review, evaluation, feedback, publishing)
- **~15% Studio infrastructure and reliability**

This is a judgement, labelled as such. The point of the ratio is to prevent the Studio from
consuming the roadmap again. Adjust only with evidence.

## 12. Review cadence

- Re-score after every farmer interview round or pilot (when they exist).
- Revisit P0 every 4–6 weeks of work.
- Any new idea enters through `PRODUCT_IDEA_CATALOG.md` with an ID and evidence note.
- Any deferral trigger that fires forces a decision in the next review, not a silent restart.

---

## Sources & confidence

| Source | Type | Confidence |
|---|---|---|
| Repository surfaces, capabilities and gaps (paths cited in the catalog) | Primary evidence | High |
| `docs/independent-audit/FINAL_ASSESSMENT.md`, `PRODUCT_OPPORTUNITIES.md` | Prior audit | High for tested behaviour |
| Effort, capacity and allocation judgements | Product judgement | **Low-medium: no team velocity or cost data** |
| Farmer demand for each loop | Reasoning | **Unvalidated; no survey data exists** |
| Competitive context | Supplied verified list | Medium; see `COMPETITIVE_PRODUCT_ANALYSIS.md` |

No schedule, budget, revenue or adoption forecast is made here. Those require data this
repository does not contain.
