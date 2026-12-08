# Product Vision V2

Date: 2026-12-07 · Supersedes the "hackathon prototype + AI studio" framing.

---

## 1. Vision

**Every farmer in Bangladesh can get a trustworthy answer, for their own plot, in their own
language, at the moment they need it, and can see who stands behind that answer.**

Krishi Bondhu is the agricultural intelligence companion that knows the farmer's land,
season and history; answers with cited, expert-curated knowledge; is honest about
uncertainty; and connects the farmer to a human when the stakes are high.

Underneath, it is a knowledge platform: agronomists and agricultural organisations curate,
review and govern the knowledge that the assistant is allowed to use. The farmer experience
and the knowledge studio are two ends of one supply chain, not two products.

## 2. Mission

Make expert agricultural knowledge usable, accountable and accessible to smallholder
farmers, starting in Bangladesh, without pretending that a language model is an agronomist.

## 3. The thesis

**Farmer-first, knowledge-spine.**

1. The farmer is the headline user. Every product decision is judged by whether it helps a
   farmer complete a real task.
2. The knowledge spine is the moat. Generic chat is easy to copy; a governed, region- and
   season-specific body of reviewed knowledge with attribution is not.
3. The Studio is the tool for the people who maintain that spine, not a generic AI console.
4. Trust is the differentiator. Provenance, uncertainty and escalation are features, not
   footnotes.

## 4. What we believe about the problem

These are design premises, not measured claims. The repository contains no field survey.

- A generic answer is often worse than no answer: it sounds confident, ignores the plot,
  and can lead to the wrong input, dose or timing.
- Advice is only useful when it is specific to crop, region, season and stage.
- Farmers already trust people: extension officers, neighbours, dealers. A digital product
  earns trust by showing its sources and by connecting to those people, not by replacing them.
- Connectivity, device capability and literacy vary widely. A product that only works on a
  good smartphone with a literate user is a product for a minority.
- Experts are scarce. Their time should be spent reviewing high-risk knowledge and cases,
  not repeating the same answer.
- Agricultural knowledge decays: a variety changes, a pest emerges, a price moves, a
  season ends. Knowledge must carry dates, status and ownership.

## 5. What Krishi Bondhu is

**An agricultural intelligence platform for Bangladesh with two experiences:**

| Experience | User | Promise |
|---|---|---|
| **Farmer assistant** | Smallholder farmer | Ask, Today, My Farm, Market, Help: one trusted companion for the season |
| **Knowledge Studio** | Agronomist, organisation, knowledge-ops | Build, review, evaluate and govern the knowledge the assistant uses |

## 6. What it is not

- Not a generic LLM console with an agriculture theme.
- Not a marketplace, social network, traceability ledger, carbon platform or lender.
- Not a replacement for DAE extension officers or a licensed agronomist.
- Not a diagnosis product that claims accuracy it has not measured.
- Not a smartphone-only product in the long run, even if it is one today.

## 7. The farmer experience: five loops

### Ask
*"I have a problem. Answer me in Bangla, tell me what to do, and show me why."*

Text, voice or photo. Grounded in the farmer's plot, crops, district, season and history.
Cited. Short by default, detailed on request. Spoken aloud. Queued offline. Escalatable.

### Today
*"What matters on my farm today?"*

Weather and irrigation window, seasonal tasks, active alerts, market movement, and one
clear next action, not a wall of widgets.

### My Farm
*"Remember my land for me."*

Plots, crops, varieties, diary, soil tests, irrigation history. The shared record that makes
every other loop specific instead of generic.

### Market
*"Should I sell now?"*

Prices with provenance, trend and honest forecast, sell/hold economics, and eventually net
price after transport.

### Help / Expert
*"This is serious. Get me help."*

Emergency guidance, damage reporting, DAE contacts, and a real case handoff to a human
expert with the context already attached.

## 8. The knowledge spine

The spine is a supply chain, not a database:

```
Source (DAE, BARI, university, NGO, expert, farmer feedback)
   → Acquire (upload / URL / seed / field note)
      → Describe (crop, region, season, authority, date, language)
         → Review (draft → approved → published → retired)
            → Retrieve (region/season/crop filtered, cited)
               → Answer (short, Bengali, uncertainty-aware)
                  → Feedback (useful / wrong / need expert)
                     → Improve (revise, retire, re-evaluate)
```

Each stage needs a visible artifact:

- **Metadata**: what this knowledge is about and who says so.
- **Review record**: who approved it, when, and what changed.
- **Evaluation**: which questions it answers correctly, measured against expert labels.
- **Answer provenance**: which reviewed items were used.
- **Feedback**: what farmers disputed or could not use.

The current Studio covers acquisition, retrieval, evaluation machinery and traces. During
this reassessment, agricultural metadata, document review status and farmer feedback were
being added to it, but the operating model (review queues, authority policy, expert-labelled
evaluation, feedback triage, coverage reporting) is not yet complete. Turning those
primitives into a real knowledge-operations product is the core V2 work.

## 9. Product principles

1. **Farmer-first, not farmer-themed.** Start from the task, the device and the language,
   not from the model capability.
2. **Knowledge over generation.** Prefer a reviewed source and a deterministic calculation
   to an unconstrained model answer.
3. **Show your work.** Every advisory carries source, region, season, date and confidence.
4. **Uncertainty is a feature.** "I am not sure" plus an escalation path beats a confident
   wrong answer.
5. **Bengali is the default, not a translation.** Voice output and short answers are part
   of the language requirement.
6. **Offline-tolerant by design.** Queue, retry and label stale data; never silently fake
   live data.
7. **Measure or don't claim.** Accuracy, adoption and impact claims require evidence.
8. **The expert's time is precious.** Automate the routine; reserve humans for review,
   edge cases and high stakes.
9. **Seasonality is the calendar.** Knowledge, tasks and alerts expire and rotate.
10. **One product, two doors.** Farmer and Studio share a narrative and a knowledge model.

## 10. Trust model

Every answer should be classifiable into one of these, and the UI should say which:

| Level | Meaning | Example |
|---|---|---|
| **Reviewed** | From an approved knowledge item with named authority | DAE-approved Boro irrigation guidance |
| **Computed** | Deterministic calculation with stated inputs | ET₀ irrigation need from weather + soil balance |
| **Live data** | External feed, with source and timestamp | NASA POWER weather |
| **Estimated** | Model output with a stated basis | Yield from synthetic-trained model |
| **General AI** | Model knowledge without a reviewed local source | General explanation |
| **Escalated** | Handed to a human expert | Case sent to an agronomist |

No answer should be presented at a higher trust level than its evidence. The existing
`simulated_data_used` flag and weather provenance labels are the seed of this model.

## 11. Designing for Bangladesh

| Design driver | Vision response |
|---|---|
| Bengali language | Bengali-first UI, answers and terminology; English for the Studio where appropriate |
| Low literacy | Voice output, short answers, icon-led navigation, read-aloud |
| Low bandwidth | Offline queue, cached knowledge, compact payloads, graceful degradation |
| Feature phones | A channel roadmap (SMS/IVR/voice) rather than pretending a PWA is universal |
| Seasonality | Crop × region × season filtering; expiry and rotation of knowledge |
| DAE network | Complement and integrate; show office contacts and escalation |
| Trust in experts | Reviewer attribution and visible authority levels |
| Cost sensitivity | Test pricing; do not assume ability or willingness to pay |

## 12. What we will not build

- Community, marketplace, traceability, sustainability and finance/credit experiences
  until the five loops are excellent.
- A generic model playground as the product's identity.
- Diagnosis accuracy claims without a labelled evaluation.
- Live-data theatre: no zero-filled weather, no unlabelled simulated prices.
- A second AI stack for the same job.

## 13. Horizons

**H1 · Deepen the core (next).**
Complete Ask (voice-out, offline queue, trust panel, escalation), unify My Farm around plots,
bring Today to a task list, add expert review metadata and workflow to the Studio, and
publish reviewed knowledge packs.

**H2 · Knowledge network.**
Multiple organisations curate and govern content; evaluation datasets are expert-labelled;
farmer feedback drives revisions; experts handle escalated cases; organisation governance
and usage analytics exist.

**H3 · Reach and channels.**
SMS/IVR/voice-call access, intermediary mode, and partnerships with DAE/NGO/telecom so the
product reaches farmers without smartphones.

No dates are promised here; the roadmap in `PRODUCT_PRIORITIZATION.md` sequences the work.

## 14. Success signals

No baseline numbers exist yet. These are the signals to instrument, not targets invented now:

- **Task completion:** farmer completes a loop action (ask → act, irrigate, sell, call).
- **Answer trust:** fraction of answers with visible provenance; farmer-reported usefulness.
- **Knowledge quality:** expert-labelled correctness and coverage by crop/region/season.
- **Review throughput:** knowledge items approved per period; median time in review.
- **Feedback loop:** disputed answers triaged and resolved.
- **Return use:** weekly active users per loop.
- **Reach equity:** share of users on low-end devices, voice, and non-smartphone channels.
- **Honesty:** count of unlabelled simulated/stale data incidents (target: zero).

## 15. Risks to the vision

- The knowledge supply chain depends on experts and institutions who may not contribute.
- The farmer app may remain smartphone-only, excluding the users who need it most.
- Diagnosis and yield claims may damage trust if marketed before measurement.
- The Studio may drift back into a generic AI console.
- The name is crowded, weakening discovery and trust.
- Funding may favour breadth (many pages) over depth (five loops).

Each risk has a mitigation in `INDEPENDENT_PRODUCT_RESEARCH.md` §10.

## 16. The vision test

If everything except the following disappeared, would this still be Krishi Bondhu?

> A farmer asks in Bangla, by voice, about their own plot and season; gets a short,
> cited answer from reviewed local knowledge; sees who approved it; can act on it; and can
> reach a human when it matters. An agronomist can see what was said, review it, and
> improve it for next season.

If yes, the vision is intact. If the answer depends on a marketplace, a leaderboard or a
model playground, it is not.

---

## Sources & confidence

| Claim | Source | Confidence |
|---|---|---|
| Current product surfaces and limits | Repository (`README.md`, `docs/`, `backend/app/intelligence/`, `frontend/src/pages/`) | High |
| Farmer needs, literacy, device and connectivity premises | Product reasoning from the supplied context | **Medium: unvalidated by field research** |
| Competitor positioning | Supplied verified competitor list; see `COMPETITIVE_PRODUCT_ANALYSIS.md` | Medium |
| Market size, adoption, revenue | None | **Unverified; not estimated** |

This vision is a bet about what farmers and agricultural organisations need. It should be
tested with interviews, pilots and measured loop usage before being treated as fact.
