# User Acceptance Testing

Real browser runs against a real backend. Every "Passed" below was executed
in this cycle; nothing is inferred from code inspection.

## Environment

| Item | Value |
|---|---|
| Date | 2026-12-07 / 08 |
| Browser | Chrome-family browser driven by Playwright through the browse extension |
| Frontend | Vite dev server, `http://127.0.0.1:5174` (proxy → backend 8011) |
| Backend | `uvicorn app.main:app`, SQLite file DB, in-process worker, no Redis (in-memory fallback) |
| AI provider | Deterministic **Mock** adapter (`mock-chat`, `mock-embed`, dim 64) configured through the Studio UI |
| External network | NASA POWER unavailable in this environment → the app fell back to labeled Bangladesh climate averages (not a failure; the fallback is honest) |
| Credentials | None used. No paid or live provider calls were made. |

Screenshots are archived under `docs/independent-audit/evidence/screenshots/`
(`landing-mobile-v3.png`, `landing-desktop-v3.png`,
`onboarding-mobile-v3b.png`, `dashboard/chat/market/field/profile-mobile-v3.png`).

## Journeys

| ID | Journey | Result | Evidence |
|---|---|---|---|
| UAT-01 | Anonymous user opens the landing page at 390×844 | **Passed** | One `h1`, no overflow, every control named, no image without alt |
| UAT-02 | Landing page at 320×640 (small phone) | **Passed after fix** | Initially two controls <44px; fixed; re-probe clean |
| UAT-03 | Register a new farmer account with intent | **Passed** | Real `POST /api/auth/register` 201 + token 200 |
| UAT-04 | Complete the 3-step farmer profile (district/upazila, crops, land, experience) | **Passed** | `POST /api/profile` 200; dashboard shows the saved district |
| UAT-05 | Intent fork page for a signed-in account with no intent | **Not exercised** | Intent was selected during registration; the fork only appears for legacy/null-intent accounts. Route renders and redirects are covered by build + routing code, not by a browser run. |
| UAT-06 | Dashboard: greeting, weather, irrigation, seasonal advisory, market flash, alerts, quick actions | **Passed after fixes** | Weather 20.2°C / 76% (climate-average fallback), market items explicitly labeled "সিমুলেটেড দাম", alerts now Bengali, district now ঢাকা |
| UAT-07 | Studio setup: add Mock provider, test, add chat + embedding models | **Passed** | Provider created; both models listed with correct roles and provider |
| UAT-08 | Create a knowledge base with crop/region/season/authority/trust metadata | **Passed** | Detail page shows "Trust: expert (DAE (test fixture)) · Crops: rice, ধান · Region: Rangpur · Season: Aman" |
| UAT-09 | Upload a text advisory, watch parse → chunk → embed → index | **Passed** | Job `completed 100%`, document `ready`, **2 chunks**, embedding dim 64 |
| UAT-10 | RAG Playground question over the indexed KB | **Passed** | Two chunks retrieved with measured scores (0.0328 / 0.0323), grounded mock answer, 251 tokens reported, trace available |
| UAT-11 | Farmer chat with the configured workspace model | **Passed after fix** | Initially failed ("LLM provider is not configured") because of the duplicate-workspace bug; after the fix the Mock model answered, cited four seeded documents and appended the Bengali safety guard |
| UAT-12 | Farmer submits negative feedback (reason + comment) | **Passed** | Confirmation shown; the item appeared in Studio → Farmer Feedback with the exact question, answer, sources and scores |
| UAT-13 | Curator marks the feedback resolved | **Passed** | Item left the "Open problems" filter |
| UAT-14 | Returning user logs out and back in; conversation continues | **Passed after fix** | Login lands authenticated; recent exchanges are restored (initially empty, fixed with the history restore) |
| UAT-15 | Mobile layout of the five farmer destinations at 390px | **Passed** | No horizontal overflow on dashboard, chat, market, field, profile |
| UAT-16 | Touch targets at 320px on landing, register and login | **Passed after fix** | No control under 44px height remains |

## Automated checks

| Check | Command | Result |
|---|---|---|
| Backend test suite | `cd backend && .venv/bin/python -m pytest -q` | **159 passed** |
| Frontend test suite | `cd frontend && npm test -- --run` | **22 passed** (5 files) |
| Frontend production build | `npm run build` | **Passed** (PWA service worker generated) |
| Frontend lint | `npm run lint` (`--max-warnings 0`) | **Passed** |
| Postgres migration path | `alembic upgrade head` on Postgres | **Not run** — no Postgres service in this environment; migration `0017` is additive and SQLite `create_all` is exercised by the suite |
| Live provider calls | any real provider | **Not run** — no credentials were used; adapters are covered by offline contract tests |
| Bengali voice input | microphone | **Not run** — no microphone in the automated browser session |
| Image diagnosis | camera upload | **Not run** — vision tiers need torch/transformers or external keys, which were intentionally not installed |
| Screen reader / axe audit | manual AT | **Not run** — only structural checks (headings, names, touch targets, overflow) were performed |

## What the browser runs revealed

The live runs, not code reading, found the highest-value defects of this
cycle: English alert copy in a Bengali UI, a hard-coded district, a duplicate
default workspace that broke the farmer's AI connection, missing conversation
restoration, and sub-44px touch targets. All are recorded with fixes in
`REASSESSMENT_BUG_TRACKER.md`.
