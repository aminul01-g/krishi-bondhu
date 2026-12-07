# Reassessment Bug Tracker

Every item was found by inspecting the working tree, operating the running
frontend in a real browser, or executing a test suite. Severity reflects user
impact, not effort.

Status legend: **FIXED** (change in the tree, evidence below) · **OPEN**
(documented, not addressed in this cycle) · **DEFERRED** (intentional product
decision).

## Fixed in this cycle

| # | Sev | Area | Defect | Evidence | Fix | Commit |
|---|---|---|---|---|---|---|
| 1 | High | Offline / CSP | The Leaflet map script loaded from `unpkg.com`, which the backend CSP forbids (`script-src 'self' …`). The real map could never load in production, and the app depended on a third-party CDN. | `backend/app/main.py` CSP header; `frontend/index.html` old script tag | Leaflet js/css/images self-hosted under `frontend/public/vendor/leaflet`; CSP `img-src` allows only OpenStreetMap tiles. The pure-SVG fallback still covers offline. | `14565d1` |
| 2 | High | Offline | Fonts were fetched from Google Fonts on every first paint; the app's core promise is low-bandwidth/offline use. | `frontend/src/index.css:1` (old) | Noto Sans Bengali + Inter downloaded as woff2 and self-hosted; `@font-face` in `frontend/src/styles/fonts.css`. | `15d8767` |
| 3 | High | UX / design | Emoji used as navigation and action icons; no shared component system; every page re-invented buttons/cards/inputs. | `Navigation.jsx:6-12` (old), repeated Tailwind strings across pages | Design tokens in `tailwind.config.js`, 60-icon stroke set, shared primitives in `frontend/src/components/ui/`. | `15d8767` |
| 4 | High | Product | Farmer surface exposed 12 routes behind 5 tabs; community, marketplace, traceability, sustainability and finance were shallow pages that diluted the core loop. | `frontend/src/App.jsx` (old), `docs/UX_AUDIT.md` | Farmer navigation is the five loops; the five pages were removed and old URLs redirect to the nearest surviving loop. Backend routers remain (documented). | `15d8767` |
| 5 | Med | Mobile UX | The chat "Context used" panel was a 288px sidebar, crushing the conversation on phones. | `ChatPage.jsx` (old SourcesPanel) | Overlay sheet below `lg`, sidebar above; closed by default on phones. | `15d8767` |
| 6 | Med | UX | Microphone permission failure used `alert()` and left no trace. | `ChatPage.jsx` old `catch { alert(...) }` | Inline dismissible error with actionable copy. | `15d8767` |
| 7 | Med | Navigation | Links to removed pages silently fell through to the landing page. | `App.jsx` catch-all route | Explicit redirect routes for the five deferred pages. | working tree |
| 8 | Med | Mobile Studio | Only the first 8 Studio sections were rendered on a phone; half the product was unreachable. | `StudioLayout.jsx` old `.slice(0, 8)` | Full section list in a horizontally scrollable nav. | working tree |
| 9 | High | Reliability | A worker that died mid-job left the row `running` forever; no retry, no recovery. | `backend/app/jobs/worker.py` (old claim) | `JOB_LEASE_SECONDS` lease; expired jobs are requeued, or failed when attempts are exhausted. Test: `test_worker_requeues_expired_jobs`. | `52c32f7` |
| 10 | High | Knowledge integrity | A document could be marked bad but was still retrieved by the farmer path; there was no review state at all. | `Document` model (old), `rag/retrieval.py` | `review_status` workflow with reviewer audit trail; `rejected` documents are excluded from retrieval. Test: `test_retrieval_excludes_rejected_documents`. | `52c32f7` |
| 11 | High | Product loop | No way for a farmer to say an answer was wrong, and no queue for a curator to act on it. | product audit | `farmer_feedback` table, `POST/GET/PATCH /api/feedback`, thumbs UI in chat with reason/comment, Studio queue. Tests: `test_farmer_feedback_loop`, `test_feedback_rejects_unknown_rating`. | `52c32f7` |
| 12 | Med | Knowledge integrity | Knowledge bases had no crop/region/season/authority/trust metadata, so a citation could not be attributed. | `KnowledgeBase` model (old) | Provenance columns + validation, surfaced on citations and in the Studio. Test: `test_kb_provenance_metadata_roundtrip`. | `52c32f7` |
| 13 | Low | Code quality | Frontend lint failed with 13 warnings (`--max-warnings 0`): unused vars, hook deps, console statements. | `npm run lint` (old) | Warnings resolved or documented with justified disables; lint is clean. | `15d8767` |
| 14 | Low | Security | CSP still allowed Google Fonts origins after fonts became local. | `main.py` CSP | Removed; only `'self'`/`data:` for styles and fonts. | `52c32f7` |
| 15 | High | i18n | Dashboard alert cards rendered raw English ("Monitor; conditions mildly favorable.") inside the Bengali-first farmer UI. | Browser run at `/app/dashboard`; `dashboard.py:149` old `.replace()` hack | Reviewed Bengali template lookup (`alert_localization.py`); unknown templates fall back to generic Bengali and are logged. Tests: `test_dashboard.py`. | `f09ea6d` |
| 16 | Med | Correctness | Greeting showed "আপনার এলাকা" even after onboarding saved a district (hard-coded). | Browser run; `dashboard.py:81` old comment | Reads `FarmerProfile.district`. Test: `test_dashboard.py`. | `f09ea6d` |
| 17 | High | Data integrity | One user had two identical "My Workspace" rows (first-request race). The farmer chat resolved the empty one and said "LLM provider is not configured" although a model was configured. | SQLite inspection of the running app; chat failure | `ensure_default_workspace` locks the user row on Postgres and writes workspace + membership in one transaction; orphan recovery included. Tests: `test_workspace_identity.py`. | `f09ea6d` |
| 18 | Med | Product loop | A returning farmer saw an empty chat; stored conversations were never restored. | Logout/login round-trip in the browser | Last six exchanges restored on mount (StrictMode-safe shared promise). | `f09ea6d` |
| 19 | Low | UX | Feedback buttons appeared on the welcome message (not an answer to a question). | Browser inspection of `/app/chat` | Only shown when the preceding message is from the farmer. | `f09ea6d` |
| 20 | Med | A11y | Header/onboarding controls under 44px (language switch 61×24, login link 71×20, back, show-password). | 320px browser probe | `min-h-11` hit areas; verified no remaining small targets at 320px. | `f1640ff` |
| 21 | Med | A11y | Primary button hover was white on `#40916C` = 3.83:1, below WCAG AA. | `DESIGN_SYSTEM_V2.md` contrast calculation | Hover is now green-700 (`#245741`), passing. | `24aefad` |
| 22 | High | AI path | `/api/market/advice` ran a CrewAI crew bound to the legacy env LLM: a farmer with a configured AI connection received "LLM provider is not configured" as a 200 answer. | Uvicorn log during browser testing | Routed through `IntelligenceOrchestrator` (workspace model, real tools, safety guard). Verified via the real API: the Mock workspace model now answers while price data still returns (26.7, flat). | working tree |

## Open (documented, not addressed here)

| # | Sev | Area | Issue | Why it matters | Where documented |
|---|---|---|---|---|---|
| O1 | High | Architecture | Three LLM stacks coexist (legacy env provider, CrewAI personas, provider adapters). | Divergent behaviour, double configuration, hard to test. | `ARCHITECTURE_AUDIT.md`, `AI_ARCHITECTURE_AUDIT.md` |
| O2 | High | Architecture | `backend/app/main.py` is a ~1.1k-line composition root with inline chat/upload endpoints. | Coupling and duplication across chat, voice and image paths. | `ARCHITECTURE_AUDIT.md` |
| O3 | High | RAG | Ranking loads every chunk into Python; pgvector/tsvector are not used for search. | Does not scale past demo corpora. | `RAG_REASSESSMENT.md` |
| O4 | Med | Security | No refresh tokens, password reset, or email verification; 24h access tokens. | Acceptable for self-host, not for a public multi-tenant service. | `ARCHITECTURE_AUDIT.md` |
| O5 | Med | Testing | No Postgres CI path; SQLite in-memory is the only automated DB. | Postgres-only features (pgvector, extensions) are unverified. | `ARCHITECTURE_AUDIT.md` |
| O6 | Med | AI quality | No expert-labelled agricultural evaluation set; vision accuracy unmeasured; yield model trained on synthetic data. | Cannot claim accuracy, only method. | `AGRICULTURAL_DOMAIN_AUDIT.md`, `AI_EVALUATION_STRATEGY.md` |
| O7 | Med | Design | Emoji remain in Soil, Diary, Market, Tips and Emergency pages. | Inconsistent with the design system. | `UX_AUDIT.md` |
| O8 | Low | i18n | Studio is English-only; Bengali copy in the farmer app is not professionally reviewed. | Limits expert usability in Bengali. | `USER_SEGMENT_ANALYSIS.md` |
| O9 | Low | Product | Organisation intent still lands on the farmer dashboard; no shared org workspace experience. | The organisation segment is not actually served. | `PRODUCT_PRIORITIZATION.md` |
| O10 | Med | AI path | Other specialist endpoints (soil, emergency, planner, recommendations, community) still run through CrewAI with the legacy env LLM. | Remaining proof of the triple-stack debt; each must be migrated like market advice was. | `AI_ARCHITECTURE_AUDIT.md` |

## Deferred by product decision

| # | Area | Decision |
|---|---|---|
| D1 | Farmer community, marketplace, traceability, sustainability, credit scoring | Removed from the farmer surface until the five core loops are excellent. Backend endpoints remain for compatibility. |
| D2 | Real-time market prices | Only shown with an explicit simulated/real source label; no invented prices. |
| D3 | Satellite NDVI | Yield input remains a weather-derived estimate, flagged as such. |
