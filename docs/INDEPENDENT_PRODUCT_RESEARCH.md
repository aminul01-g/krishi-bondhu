# Independent Product Research

Date: 2026-12-07 · Scope: a product-level reassessment of Krishi Bondhu, independent of the
implementation audit · Evidence: repository inspection, prior audit documents, and a
provided competitor set verified externally by web search.

> **Evidence convention used across this document set**
> - **Repo evidence** = a claim grounded in a file or measured artifact in this repository.
> - **Researched finding (external)** = a claim about the market or a competitor, drawn from
>   the verified competitor list supplied for this reassessment; it is not a measurement
>   made here.
> - **Unverified** = a number or claim that has not been measured or sourced. It is not
>   estimated, and it is not asserted.

---

## 1. Research question

> Can Krishi Bondhu become a credible agricultural intelligence product for Bangladesh by
> putting a farmer-first surface on top of an expert-curated, region-specific knowledge
> spine, while the Studio becomes the place where agronomists and organisations build,
> evaluate and govern that knowledge?

This is a product-strategy question, not a code-quality question. It asks whether the
product's value proposition, audience and knowledge supply chain are coherent enough to
invest in.

## 2. Method and evidence base

| Input | Use | Confidence |
|---|---|---|
| `README.md` and `docs/PROJECT_AUDIT.md` | What the product claims and contains | High for inventory |
| `docs/independent-audit/*.md` | Live-tested UX, RAG, architecture and strategy findings | High, but small-sample and audit-authored |
| `backend/app/intelligence/*.py` | The farmer answer pipeline as implemented | High (code-level) |
| `frontend/src/pages/*` and `.../studio/*` | Surface inventory and navigation | High (code-level) |
| Provided competitor set (verified via web search) | Competitive framing | Medium: names and one-line descriptions only |
| Field surveys, farmer interviews, usage telemetry | **Not available** | None |

No primary user research was conducted for this reassessment. No market-size, user-count or
survey figure is asserted anywhere in these documents. Where a decision depends on a number
that does not exist yet, the document says so and proposes how to obtain it.

### Snapshot and concurrency note

The repository working tree was being actively modified during this reassessment (for
example, knowledge-spine columns and a farmer-feedback model appeared in
`backend/app/models/platform_models.py` between two reads, and deferred farmer pages were
being removed). Code-level statements below describe the inspected snapshot and are phrased
as capability assessments rather than line-level guarantees. Product-level conclusions are
drawn from the documented audits and remain valid even as the implementation advances.

## 3. What the product is today (repo evidence)

Krishi Bondhu currently ships **two interfaces over one account system**:

1. **A Bengali-first farmer app** under `/app/*`, with a five-tab mobile navigation that
   now names the five loops: Today, Ask, My Farm, Market, Me
   (`frontend/src/components/layout/Navigation.jsx`).
2. **An AI/RAG Studio** under `/studio/*`, grouped into Workspace, Knowledge Operations,
   RAG Engineering, AI Infrastructure, Agents & Automation, Observability, Farmer Product
   and Settings (`frontend/src/components/layout/StudioLayout.jsx`).

### 3.1 The farmer answer path

`backend/app/intelligence/orchestrator.py` implements a five-stage pipeline:

1. Assemble farmer context: profile (district, upazila, crops, land, experience), GPS,
   recent diary entries, extracted memory facts, and calendar season
   (`farmer_context.py`).
2. Retrieve knowledge: workspace knowledge bases plus the seeded system KB when
   `KB_RAG_ENABLED=true`, ranked with BM25; otherwise the in-code bilingual corpus
   (`retrieval.py`, `knowledge_corpus.py`, 14 starter documents).
3. Classify intent with deterministic Bengali/English keyword rules and call real domain
   tools: `weather`, `water_balance`, `market`, `yield`, `diary` (`intent.py`, `tools.py`).
4. Synthesise with the user's default workspace chat model, falling back to the
   environment-configured model (`orchestrator.py`).
5. Apply a deterministic agricultural safety guard, then return answer, sources, tool
   traces, confidence and a `simulated_data_used` flag.

This is a genuine grounded-answer design, not a chat wrapper. It is also the strongest
existing expression of the "knowledge spine" thesis.

### 3.2 The farmer surfaces

- **Ask** (`ChatPage.jsx`): Bengali/English chat, SSE streaming, voice recording and audio
  upload, image upload, text-to-speech toggle, offline guard that blocks sending while
  offline.
- **Today** (`DashboardPage.jsx`): greeting and district, seasonal advisory card explicitly
  labelled as a calendar guide, weather plus irrigation badge, market flash with a
  "সিমুলেটেড দাম" (simulated price) label, active alerts, quick actions.
- **My Farm**: diary, field hub with a Leaflet map of nearby agro-input dealers, soil,
  water/irrigation, planner.
- **Market** (`MarketPage.jsx`): wholesale prices, price history and forecast chart,
  sell-now vs hold economics.
- **Help/Expert** (`EmergencyPage.jsx`): 3331 helpline action, damage report with photos,
  district agriculture-office phone lookup and WhatsApp forwarding, plus an
  IndexedDB-backed offline report queue (`utils/emergencyDb.js`, `hooks/useEmergencyQueue.js`).

### 3.3 The Studio

The Studio is a real multi-provider AI workbench: encrypted BYOK credentials, model
registry, knowledge-base ingestion, RAG playground, retrieval inspector, evaluation
metrics, agents, workflows, traces and usage analytics (see `README.md` and
`docs/independent-audit/IMPLEMENTATION_AUDIT.md`). At first inspection its knowledge model
was generic: knowledge bases carried a name, description, tags and chunking config, and
documents carried `source_type`, `source_url` and a free-form `doc_metadata` JSON column
(`backend/app/models/platform_models.py`). During this reassessment the working tree gained
agricultural metadata (crop tags, region, season, source authority, trust level), document
review status with reviewer fields, and a farmer-feedback model, plus API and Studio
surfaces for them (`backend/app/api/endpoints/knowledge.py`, `feedback.py`,
`frontend/src/pages/studio/FeedbackPage.jsx`). What is still not demonstrated end-to-end is
the **workflow**: review queues and publishing/rollback, expert-labelled evaluation,
feedback triage into content fixes, and coverage reporting. The primitives are arriving;
the operating model is the product gap.

### 3.4 Honest limits already documented in the repo

- Crop-image diagnostic accuracy is unmeasured (no labelled image set); the README says
  no accuracy has been measured for any vision tier.
- The yield model is trained on 800 synthetic rows (seed 42); NDVI is weather-derived and
  flagged `ndvi_estimated` (`README.md`).
- Market forecasting uses Prophet on live history when available, otherwise a calibrated
  seasonal model; simulated values are labelled.
- Retrieval quality has only been measured on small controlled sets (e.g. 0.875 hit-rate
  on 8 judged queries with mock embeddings), not on a production corpus
  (`docs/independent-audit/AI_RAG_QUALITY_AUDIT.md`).
- No expert-labelled agronomy accuracy data exists.
- The mobile/device accessibility pass is incomplete.

## 4. Operating context: Bangladesh realities that must shape the design

These are design constraints to reason about, not measured claims. No statistic is
attached because none was verified for this document.

| Reality | Product implication |
|---|---|
| Smallholder farms, often fragmented plots | "My Farm" must model multiple plots and crops, not one farm record. Advice must be plot-specific. |
| Low bandwidth and unstable connectivity | Retrieval, advice and citations must degrade gracefully; queue questions and photos; keep emergency queueing offline-first. |
| Feature phones remain common | A smartphone PWA alone cannot claim to serve all farmers. SMS/IVR/voice-call channels are a strategic requirement, not a nice-to-have. |
| Bengali literacy varies; voice-first usage is common | Voice input is not enough: voice **output**, short spoken-style answers, and low-text navigation are the real accessibility bar. |
| DAE extension network is the trust anchor | Provenance and escalation to DAE/expert humans must be visible, and the app should complement rather than pretend to replace extension officers. |
| Three cropping seasons (Aus, Aman, Boro) and local micro-climates | Knowledge must be filtered by crop × region × season; generic national advice is not credible. |
| Trust depends on who said it | Every advisory needs source, authority and review status. This is the core of the knowledge spine. |

## 5. Product thesis (established)

**Farmer-first, knowledge-spine.**

Krishi Bondhu is an agricultural intelligence platform:

- **Farmer assistant** grounded in expert-curated, region-specific knowledge.
- **Studio** where agronomists and organisations build, evaluate and govern that
  knowledge.

The farmer surface is the headline. The Studio is a power tool for the people who supply
and govern knowledge. The product is not a generic LLM console with a farm skin, and it is
not a marketplace or social network.

## 6. The five farmer loops (established)

| Loop | Job to be done | Current surface | Current state (repo) | Main gap |
|---|---|---|---|---|
| **Ask** | "I have a problem: answer me, in my language, with something I can act on." | Chat | Voice/image/text input, citations, safety guard, offline guard | Answers can be long and literate; no offline question queue; no expert escalation |
| **Today** | "What matters today on my farm?" | Dashboard | Weather, irrigation badge, seasonal card, alerts, market flash | No task list tied to plot/season; alerts are not expert-authored in a review workflow |
| **My Farm** | "Remember my land, crops and history for me." | Field hub, diary, soil, water, planner | Plot-adjacent features exist, diary exists | No single canonical plot/crop record that all loops read from |
| **Market** | "Should I sell now, and where?" | Market page | Prices, trend, forecast, sell/hold logic | Forecast provenance varies; net-of-transport price and mandi choice are thin |
| **Help/Expert** | "When it is serious, connect me to help." | Emergency page | 3331 action, damage report, district office phone, offline queue | No escalation case that carries context to a human expert, no case status |

Community, marketplace, traceability, sustainability and finance/credit pages exist in the
codebase but are **deferred or removed** until the core is excellent. They are not part of
the product definition in this reassessment.

## 7. The Studio as agricultural knowledge operations (established)

The Studio should be repositioned from "multi-provider AI/RAG platform" to
**agricultural knowledge operations**:

- Knowledge objects carry **crop, region, season, source, authority and review status**.
- Experts can **draft, review, approve, publish and retire** knowledge.
- **Evaluation** uses expert-labelled agricultural questions, not only generic retrieval
  proxies.
- **Farmer feedback** (answer helpful / wrong / needs expert) flows back to the knowledge
  owner.
- Providers and models are an implementation detail underneath, not the product story.

At the start of this reassessment the Studio was closer to a general AI workbench with
agricultural templates; it is now being restructured around "Knowledge Operations" in the
working tree. That is a positioning shift in progress, not a finished product: the
underlying ingestion, retrieval, evaluation and trace machinery is a real foundation, and
the editorial operating model still has to be built and used.

## 8. Key findings

**F1. The two-product seam is the central product risk.** The farmer app and the Studio
share accounts but not a narrative. The farmer surface is warm and Bengali; the Studio is
generic slate/emerald SaaS (`docs/independent-audit/UX_UI_AUDIT.md`). The knowledge spine is
the only story that makes them one product.

**F2. Grounding exists; trust presentation is incomplete.** The orchestrator returns
sources, tool traces, confidence and a simulated-data flag, but the farmer UI exposes these
unevenly. Trust is the differentiator and must become a visible feature ("why this answer?"),
not a backend field.

**F3. Breadth has outrun depth.** Many farmer pages and Studio destinations accumulated
while core loops (offline Ask, plot record, expert escalation) remain partial. The current
working tree is consolidating this (five-loop navigation, deferred pages removed), but the
loop-completion problem is the same. This is the classic prototype failure mode: many
demos, few loops.

**F4. The knowledge supply chain is only beginning.** Metadata, review status and farmer
feedback are now being wired in, but the operating model (review queues, authority policy,
expert-labelled evaluation, feedback triage, coverage reporting) is not yet a product. Until
it is, "knowledge spine" is a seeded corpus plus a well-instrumented KB tool.

**F5. Voice is an input, not yet an experience.** Chat supports recording and TTS, but the
answer format is still long-form text for literate users. Feature-phone and low-literacy
users need short spoken answers and non-smartphone channels.

**F6. Offline support is uneven.** Emergency reports queue in IndexedDB; Ask simply blocks
when offline (`ChatPage.jsx`). For rural connectivity that is backwards: routine questions
should queue too.

**F7. Data honesty is a real strength to protect.** Simulated prices are labelled, weather
falls back to a labelled climate average, yield flags estimated NDVI, and the safety guard
is deterministic. This is the brand's credible differentiator, but each label must stay
true as features are added.

**F8. Diagnosis is the most competitive, least defensible claim.** Image diagnosis accuracy
is unmeasured, while global and local competitors lead with it. Krishi Bondhu should lead
with trusted, cited advisory and knowledge provenance, and treat diagnosis as a supported
input with honest uncertainty.

## 9. Competitive context (researched findings, external)

The verified set includes Dr.Chashi, ChashiPlus, BAMIS, Plantix, BDFarmMate-AI,
KrishokBondhu (arXiv 2510.18355), Krishi Sheba and Gacher Doctor. Each is described in
`COMPETITIVE_PRODUCT_ANALYSIS.md`. In summary:

- Crop diagnosis and Bengali advisory are crowded, with both global and Bangladeshi
  entrants.
- Official extension (BAMIS) owns institutional legitimacy.
- Bengali voice advisory has research validation (KrishokBondhu).
- **Knowledge operations for agricultural organisations is the least contested space** in
  the verified set, and it is where the Studio can differentiate.
- The **name is crowded**: krishibondhu.com, kbondhu.com and Obhizatrik's Krishi Bondhu
  assistant create confusion. This is a documented product risk requiring a naming and
  positioning decision.

## 10. Risks

| Risk | Severity | Mitigation |
|---|---|---|
| Name collision and brand confusion | High | Decide on a distinct product name or lock a clear descriptor ("Krishi Bondhu: agricultural intelligence for Bangladesh") and verify domains/trademarks before scaling |
| Diagnosis accuracy claims outrun evidence | High | Keep uncertainty language; never market accuracy without a labelled evaluation |
| Generic Studio dilutes the story | High | Reposition around agricultural knowledge operations; hide generic AI plumbing as "infrastructure" |
| Farmer app is smartphone-only in practice | High | Add SMS/IVR/voice channel plan; measure feature-phone reach |
| Simulated or stale data presented as live | High | Keep provenance labels visible at the point of advice; add tests that fail on unlabelled fallbacks |
| Expert content does not materialise | High | Partner with DAE/NGO/agronomy institutions; make review workflow and attribution worth their time |
| Two products, one funnel | Medium | Intent fork exists (`OnboardingPage.jsx`); follow through with separate onboarding and navigation |
| Over-building before validation | Medium | Enforce the five-loop scope; defer community, marketplace, traceability, sustainability, finance |

## 11. Open questions (to answer with real users, not assumption)

1. Which farmer segment is the beachhead: smartphone-capable smallholders, or
   feature-phone users reached through an intermediary (DAE officer, dealer, NGO)?
2. Will farmers trust an answer more because it is cited to an expert-reviewed source?
   (Testable with a small labelled comparison.)
3. Which loop drives return use: Ask, Today, or Market? (Requires event telemetry, which
   does not yet exist as a product metric.)
4. Will agronomists use a review workflow, and what minimum workflow is worth their time?
5. Who pays? Farmer subscription, organisation licensing, DAE/NGO contracts, or input
   company sponsorship? No revenue evidence exists in the repo.
6. Is voice output sufficient for low-literacy users, or is a human/IVR channel required
   for the first version?

## 12. Recommendations

1. **Make the five loops the product.** Remove or hide deferred pages; finish Ask, Today,
   My Farm, Market and Help before adding anything new.
2. **Build the knowledge spine before more AI features.** Agricultural metadata, review
   workflow, source authority and farmer feedback are the moat.
3. **Reposition the Studio** as knowledge operations and keep the provider/RAG machinery as
   infrastructure.
4. **Lead with provenance, not diagnosis.** Compete where the product can be honest and
   trustworthy; treat photo diagnosis as one input with stated uncertainty.
5. **Design for the feature phone from the start** (SMS/IVR/voice-out) even if delivered in
   a later phase.
6. **Resolve the name collision** before any public marketing spend.
7. **Instrument the loops** so the next version of this research can replace assumptions
   with measured behaviour.

---

## Sources & confidence

| Source | Type | URL | Confidence / what is unverified |
|---|---|---|---|
| This repository (`README.md`, `docs/`, `backend/app/intelligence/`, `frontend/src/pages/`) | Primary product evidence | Local | High for what exists; does not establish user demand |
| `docs/independent-audit/*` | Prior audit evidence | Local | High for tested behaviour; small sample, audit-authored |
| KrishokBondhu research paper | External competitor | https://arxiv.org/abs/2510.18355 | Medium: paper existence verified in the supplied list; product status beyond the paper is unverified |
| ChashiPlus | External competitor | https://farmercare.asia | Medium: site named in the supplied list; feature depth not independently verified here |
| Dr.Chashi, BAMIS, Plantix, BDFarmMate-AI, Krishi Sheba, Gacher Doctor | External competitors | No URL verified in this session | Low-medium: one-line descriptions only; do not attribute capabilities beyond them |
| krishibondhu.com, kbondhu.com, Obhizatrik's Krishi Bondhu assistant | Name collisions | No URL verified in this session | Medium: collision reported in the supplied research; trademark status unverified |
| Farmer income, smartphone penetration, market size, user counts | Quantitative context | None | **Unverified and deliberately not estimated** |
