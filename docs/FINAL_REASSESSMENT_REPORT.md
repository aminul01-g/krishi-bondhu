# Final Reassessment Report

**Subject:** Krishi Bondhu (কৃষি বন্ধু) — Bengali agricultural assistant + AI/RAG Studio
**Branch:** `mission/transformation`
**Period:** 2026-12-07 / 08
**Verdict in one line:** the product was a strong demo with real engineering and a split identity; this cycle turned it into a coherent **farmer-first agricultural intelligence platform with a knowledge spine**, and it is still honest about what it has not done.

---

## 1. Method and evidence

The assessment was made independently of previous development reports:

- Every backend and frontend module named in this report was read directly.
- The application was **operated in a real browser** against a real backend
  (SQLite, in-process worker, deterministic Mock AI provider) through the
  journeys in `USER_ACCEPTANCE_TESTING.md`.
- The automated suites were executed: **159 backend tests**, **22 frontend
  tests**, production build and lint.
- Claims about competitors come from web research, not memory:
  Dr.Chashi, ChashiPlus, BAMIS (DAE), Plantix, BDFarmMate-AI, KrishokBondhu
  (arXiv 2510.18355), Krishi Sheba and Gacher Doctor; plus the name collisions
  `krishibondhu.com`, `kbondhu.com` and Obhizatrik's Krishi Bondhu assistant.

No provider credentials were used. No paid service was called. No performance
number or agricultural accuracy figure is claimed without measurement.

## 2. What was wrong with the previous product

1. **No single user.** A Bengali farmer, an AI developer and an agricultural
   organisation went through one onboarding into two very different products.
2. **Breadth over depth on the farmer side.** Sixteen farmer pages existed;
   most were shallow. There was no reason to return daily beyond chat.
3. **A generic Studio.** Real provider/RAG engineering, but it competed with
   Dify/RAGFlow/LangSmith on their terms and had no agricultural identity.
4. **No knowledge trust model.** A knowledge base had tags, but no crop,
   region, season, authority, trust level or review state. A farmer could not
   tell a DAE manual from an anonymous upload.
5. **No feedback loop.** A wrong answer disappeared into the conversation; a
   curator had no queue and no evidence to act on.
6. **A split design language.** Emoji-as-icons and ad-hoc cards on the farmer
   side, slate/emerald SaaS on the Studio side, Google Fonts over the network,
   a Leaflet script from a CDN that the backend CSP blocked.
7. **Real bugs behind the surface.** English alerts inside the Bengali
   dashboard, a hard-coded district, duplicate default workspaces that broke
   the farmer's AI connection, no conversation restoration, stranded jobs after
   a worker crash, sub-44px touch targets.

## 3. Assumptions challenged

| Previous assumption | Challenge | Outcome |
|---|---|---|
| "More farmer features = better product" | Farmers need five excellent loops, not sixteen screens | Five-loop navigation; five pages removed, old URLs redirect |
| "The Studio is a generic AI platform" | Its only defensible angle is agricultural knowledge operations | Studio repositioned around provenance, review, evaluation and feedback |
| "All three LLM paths are needed" | CrewAI personas are tool-less prompt wrappers | Documented for removal; not removed this cycle (see §12) |
| "Python-side retrieval is fine" | It is O(corpus) per query | Documented target; not migrated this cycle |
| "Emoji are acceptable icons" | They render differently per device and carry no weight system | Replaced throughout the shell and core pages with a stroke icon set |
| "Google Fonts / CDN is fine" | Offline-first and CSP make them wrong | Fonts and Leaflet self-hosted |
| "A configured model is enough" | Duplicate default workspaces silently broke the connection | Workspace creation made idempotent and tested |
| "Tests passing = product works" | Browser runs found defects tests did not | Acceptance testing added as a required gate |

## 4. Ideas generated and selected

The idea catalogue (`PRODUCT_IDEA_CATALOG.md`, ~40 ideas) was scored in
`PRODUCT_PRIORITIZATION.md`. The selected set implemented or introduced here:

| Idea | Why selected | Where implemented |
|---|---|---|
| Five-loop farmer surface | Only way to make the core excellent | `App.jsx`, `Navigation.jsx`, removed pages |
| Knowledge provenance metadata | Trust is the moat | `platform_models.py`, Studio KB form, citation chips |
| Document review lifecycle | Curators need a way to withdraw bad sources | `knowledge.py`, KB detail review select, retrieval exclusion |
| Farmer feedback → curator queue | Turns field failures into corpus fixes | `feedback.py`, chat thumbs UI, `FeedbackPage.jsx` |
| Trust-aware citations | Farmer sees where a claim comes from | `orchestrator.py`, `chat_stream.py`, `ChatPage.jsx` |
| Field Almanac design system | Consistency and accessibility across two surfaces | `tailwind.config.js`, `components/ui/`, self-hosted fonts |
| Offline-safe shell | Core promise of the product | Self-hosted fonts/Leaflet, CSP tightening |
| Job lease recovery | Reliability without a broker | `jobs/worker.py` |
| Conversation restoration | Returning users must not lose context | `ChatPage.jsx`, `getConversations` |

Deferred: farmer community, marketplace, traceability, sustainability, credit
scoring.

## 5. Decision ledger

| Module | Decision | Reality after this cycle |
|---|---|---|
| Auth, workspaces, roles | **KEEP / IMPROVE** | Kept; default-workspace creation made idempotent. Refresh tokens/password reset still missing. |
| Provider adapters + encrypted BYOK | **KEEP** | Kept intact. Retries/streaming/fallback chains still missing. |
| RAG ingestion, chunking, hybrid retrieval | **IMPROVE** | Kept; reviewed-document exclusion added. Postgres-native ranking not done. |
| Evaluation service | **KEEP** | Kept; generation-level metrics still missing. |
| Studio pages | **KEEP / REDESIGN** | All routes kept; shared UI moved to the design tokens; IA renamed around knowledge operations. |
| CrewAI personas and crews | **REMOVE (planned)** | Still present. Core chat path already prefers the orchestrator. |
| Legacy env LLM stack | **REMOVE (planned)** | Still present as the fallback when no workspace model exists. |
| `main.py` inline chat/upload endpoints | **REFACTOR (planned)** | Still inline; documented in the architecture set. |
| Worker in the web process | **IMPROVE** | Lease recovery added; separate entrypoint still planned. |
| Farmer pages: community, marketplace, traceability, sustainability, finance | **REMOVE / DEFER** | Removed from routing and navigation; backend routers left mounted; old URLs redirect. |
| Emoji iconography, Google Fonts, Leaflet CDN | **REPLACE** | Done. |
| Design system and primitives | **INTRODUCE** | Done: tokens, 60 icons, shared primitives, self-hosted Bengali type. |
| Knowledge trust / review / feedback | **INTRODUCE** | Done end-to-end with tests and browser verification. |

## 6. What actually changed (evidence)

Commits on `mission/transformation`:

| Commit | Change |
|---|---|
| `15d8767` | Design system, icon set, five-loop farmer navigation, five pages removed, core pages rebuilt |
| `52c32f7` | KB provenance, document review, farmer feedback loop, worker lease, migration `0017`, CSP tightening, new tests |
| `c685f78` | API/development/deployment guides updated |
| `7bb1e4a` | 17-document independent reassessment set |
| `14565d1` | Leaflet self-hosted (CSP-blocked CDN removed), Studio shared UI on design tokens, Overview rebuilt |
| `f1640ff` | 44px touch targets, full Studio nav on mobile, redirects for removed pages |
| `beaadd5` | Emoji removed from market/diary/chat surfaces; trust shown on citations |
| `24aefad` | WCAG AA primary-button hover |
| `f09ea6d` | Bengali alerts, real district, restored chat history, idempotent workspace, feedback-on-answers-only |

Plus the preserved pre-existing WIP checkpoint `586d2e1` (intent fork, seasonal
advisory, audit evidence), committed before any change so nothing was lost.

## 7. Architecture

**Changed:** the Studio shared layer now inherits the design system; job
claiming is lease-safe; default-workspace creation is transactional and
race-safe; knowledge documents carry review state that retrieval respects.

**Validated and retained:** the modular monolith (FastAPI + React SPA +
Postgres/SQLite + DB-backed worker), workspace isolation, provider adapter
layer, and the parse → chunk → embed → index pipeline.

**Documented target, not implemented:** one LLM path through the adapters,
CrewAI removal, `main.py` router extraction, pgvector/tsvector retrieval,
separate worker entrypoint, Postgres CI. `TARGET_ARCHITECTURE_V2.md` and the
15 ADRs describe the migration; this report does not pretend it is finished.

## 8. Design

The "Field Almanac" direction was adopted: warm paper, field green, turmeric
accent, self-hosted Noto Sans Bengali + Inter, a stroke icon set (no emoji as
UI icons), 44px+ touch targets, visible keyboard focus, reduced-motion support,
and shared primitives. The farmer surface and the Studio now visibly belong to
the same product while keeping different densities.

Verified in the browser: no horizontal overflow at 320px or 390px on landing,
onboarding, dashboard, chat, market, field or profile; no sub-44px controls on
the public flows; one `h1` per page; all controls named. Not done: a full
screen-reader/axe audit, dark mode (never existed), and the remaining emoji in
Soil/Tips/Emergency.

## 9. AI and RAG

**Improved:** trust-aware citation payloads; review-status filtering in
retrieval; farmer feedback tied to the exact answer and sources; farmer chats
served by a workspace model are traced (`farmer_chat`).

**Verified in the browser:** a real KB ingestion (2 chunks, dim 64), hybrid
retrieval in the Playground with measured scores, grounded Mock chat, token
reporting, and the farmer chat using the same workspace model.

**Still weak:** Python-side ranking at O(corpus), no retries/streaming/fallback
chains, no generation-quality evaluation (faithfulness, citation correctness)
and no expert-labelled agricultural evaluation set. No accuracy claim is made.

## 10. Agricultural intelligence

**Improved:** every citation can now carry crop/region/season/authority/trust;
rejected sources cannot reach a farmer; unknown English alert templates can no
longer leak into the Bengali UI; the district shown is the farmer's real one;
the chemical-safety guard remains on every answer.

**Unchanged and honestly limited:** weather is real when NASA POWER responds
(otherwise labelled climate averages), market prices can be simulated and are
flagged, the yield model uses synthetic training data, and vision accuracy is
unmeasured. The system KB is a 14-document seed, not an expert-reviewed corpus.
The knowledge-spine machinery now exists to build that corpus; it has not been
filled with invented agronomy.

## 11. User testing, defects and tests

Live browser testing found: English dashboard alerts, hard-coded district,
duplicate default workspace (which broke AI answers), missing history
restoration, feedback on the welcome message, sub-44px controls, and a
CSP-blocked map CDN. All are fixed and listed with evidence in
`REASSESSMENT_BUG_TRACKER.md`.

| Check | Result |
|---|---|
| Backend (`pytest`) | **159 passed** |
| Frontend (`vitest`) | **22 passed** |
| Production build | Passed |
| Lint (`--max-warnings 0`) | Passed |
| Browser journeys | 16 executed; 11 passed, 5 passed after a fix, 1 not exercised (intent fork with a null-intent account) |
| Postgres migration | Not run (no Postgres service) |
| Live providers / voice / vision | Not run (no credentials, microphone or vision models) |

## 12. What remains incomplete

1. CrewAI personas and the legacy env LLM stack still exist; the target is one adapter path.
2. `main.py` is still a large composition root with inline chat/upload endpoints.
3. Retrieval still ranks in Python; pgvector/tsvector are not used for search.
4. No Postgres CI; migration `0017` was exercised on SQLite only.
5. No refresh tokens, password reset or email verification.
6. No expert-labelled agricultural evaluation set; vision accuracy still unmeasured.
7. Studio is English-only; the farmer app is not yet fully i18n-clean (TTS banner copy).
8. Remaining emoji in Soil/Tips/Emergency pages.
9. No screen-reader or automated axe audit; no real-device pass.
10. Organisation intent still lands on the farmer dashboard.

These are documented, not hidden. The mission explicitly allows an honest
"remaining limitations" section; it does not allow pretending they are done.

## 13. Why this is meaningfully better

- **It now has a user and a promise:** five farmer loops, plus a Studio whose job is agricultural knowledge operations.
- **It has a trust model:** provenance metadata, a review lifecycle, retrieval exclusion of rejected sources, and trust shown at the point of advice.
- **It learns from the field:** a thumbs-down becomes a curator queue item with the exact question, answer and sources.
- **It looks and behaves like one product**, with a Bengali-first design system, offline-safe assets and accessible touch targets.
- **It is more reliable:** stranded jobs recover, default workspaces are unique, and returning users keep their conversation.
- **It is more honest:** every limitation above is written down, and every claim in this report has a commit, a test or a browser run behind it.

The product is not finished. It is now pointed in a defensible direction, with a working knowledge spine, a coherent interface and a verified core loop.

## 14. Evidence index

- Product/UX: `INDEPENDENT_PRODUCT_RESEARCH.md`, `USER_SEGMENT_ANALYSIS.md`, `COMPETITIVE_PRODUCT_ANALYSIS.md`, `PRODUCT_IDEA_CATALOG.md`, `PRODUCT_VISION_V2.md`, `PRODUCT_PRIORITIZATION.md`, `UX_AUDIT.md`, `DESIGN_SYSTEM_V2.md`, `INFORMATION_ARCHITECTURE_V2.md`
- Architecture: `ARCHITECTURE_AUDIT.md`, `TARGET_ARCHITECTURE_V2.md`, `ARCHITECTURAL_DECISIONS.md`
- AI/agriculture: `AI_ARCHITECTURE_AUDIT.md`, `RAG_REASSESSMENT.md`, `AI_EVALUATION_STRATEGY.md`, `AGRICULTURAL_DOMAIN_AUDIT.md`, `AGRICULTURAL_INTELLIGENCE_V2.md`
- Verification: `USER_ACCEPTANCE_TESTING.md`, `REASSESSMENT_BUG_TRACKER.md`, `independent-audit/evidence/screenshots/`
