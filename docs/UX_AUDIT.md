# UX Audit

**Product:** Krishi Bondhu (কৃষি বন্ধু) — Bengali farmer app + AI/RAG studio
**Date:** 2026-12-07
**Scope:** Farmer surface (`/app`), Studio surface (`/studio`), onboarding, navigation, accessibility, language/voice, offline behaviour.
**Method:** Code inspection of the working tree (`frontend/src/`, `backend/app/`), plus the existing browser evidence recorded in `docs/independent-audit/UX_UI_AUDIT.md` and `docs/INDEPENDENT_TRANSFORMATION_REPORT.md`. No new user tests were run and no new measurements were taken; anything that would require them is marked as an evidence gap.

> **Snapshot note:** the working tree contained uncommitted reassessment work while this audit was written (knowledge-spine metadata, feedback loop, five-loop navigation, shared UI primitives). Line numbers describe the state read during this audit and may drift as that work lands.

---

## 1. Verdict

The farmer experience has a real identity and a coherent mobile shell, but it is still organised as a **feature catalogue** rather than the **five loops** the product is now committed to. The Studio is a competent RAG workbench whose navigation has grown to 17 links and whose first-run story depends on the user knowing what a knowledge base, a RAG configuration and an evaluation run are. The single biggest UX risk is not visual polish; it is that a new farmer and a new curator each land in a surface built for the other audience.

| Dimension | Assessment | Basis |
|---|---|---|
| Farmer identity | Strong | Warm paper/green palette, Bengali-first defaults, bottom tab bar |
| Farmer task clarity | Mixed | 12 farmer routes, 5 tabs, several features reachable only through hub pages |
| Studio identity | Improved but still thin | Now shares tokens with the farmer app; 17 links in 8 groups |
| Studio first-run clarity | Weak | Overview checklist exists, but concepts are not explained at the point of use |
| Bilingual behaviour | Inconsistent | Defaults Bengali, but strings are hard-coded in several components and the TTS prompt is English-only |
| Accessibility | Partial | Good focus ring and skip link; contrast and target-size failures remain |
| Offline story | Overstated | Banner + emergency-report IndexedDB only; no general request queue |
| Trust/provenance | Improving | Citations and trust metadata exist in the pipeline; most of it is not surfaced to farmers |

---

## 2. Observed facts

### 2.1 Navigation and product shape

- The farmer shell has exactly five bottom tabs (`frontend/src/components/layout/Navigation.jsx`, `PRIMARY_TABS`): today, ask, farm, market, me. This is the right count and the right mobile pattern.
- The farmer app still exposes 12 routes under `/app` (`frontend/src/App.jsx:84-98`): dashboard, chat, market, diary, tips, emergency, soil, water, planner, field, profile, profile/edit. Community, marketplace, traceability, sustainability and finance pages were removed from routing in the working tree; the backend routers for them are still mounted (`backend/app/main.py`, router block).
- The Studio sidebar has **17 links across 8 groups** (`frontend/src/components/layout/StudioLayout.jsx:9-44`). On mobile the sidebar disappears and the first **8** links are rendered as pills (`StudioLayout.jsx:157`, `.slice(0, 8)`); the remaining destinations are unreachable from the mobile chrome.
- Workspace creation still uses `window.prompt` and `window.alert` (`StudioLayout.jsx:73,83`) instead of an in-product dialog.

### 2.2 The five farmer loops

| Loop | Current surface | Observed friction |
|---|---|---|
| **Ask** | `/app/chat` (SSE streaming, voice and image entry, TTS, citations, thumbs feedback) | Long answers are rendered as markdown prose with no short/long control; the source panel's own comment says the backend "does not yet stream" citations (`frontend/src/pages/ChatPage.jsx:63-67`) while the SSE contract in `backend/app/api/endpoints/chat_stream.py:8-48` does emit citation and tool events. The comment is stale and contradicts the UI code 180 lines later. |
| **Today** | `/app/dashboard` | The page mixes greeting, seasonal advisory, weather, irrigation badge, market flash, alerts and quick actions. There is no single "what should I do today" answer; urgency is spread across cards. |
| **My Farm** | `/app/field` + diary, planner, soil, water | The Field Hub combines a Leaflet map, an SVG radial plot, dealer lists, listings and six tool cards (`frontend/src/pages/FieldHubPage.jsx`). It is a command centre for everything spatial, not a profile of *my* farm. No plot/land record exists as a first-class object. |
| **Market** | `/app/market` | Price advice and trends exist; the deferred marketplace surface was the only place to transact. After deferral, the loop ends at information. |
| **Help / Expert** | `/app/emergency` + tips | Emergency is a damage-report and helpline surface. There is no expert question queue, no appointment or follow-up, and no visible escalation path from an Ask answer to a human. |

### 2.3 Language, voice and content

- i18n defaults to Bengali (`frontend/src/utils/i18n.js:6`, `savedLang = localStorage.getItem('kb_lang') || 'bn'`), which matches the product promise.
- The two API clients disagree on the language fallback: `frontend/src/services/api.js:33` sends `'bn'` when nothing is stored, `frontend/src/services/studioApi.js:26` sends `'en'`. Same user, same browser, different answer language depending on which client made the call.
- Hard-coded Bengali strings bypass i18n in several places: the tab labels (`Navigation.jsx`, `labelBn`), Field Hub tool cards (`FieldHubPage.jsx:51-58`), and profile links (`ProfileHubPage.jsx:8-13`). An English-language user still sees Bengali labels.
- The TTS onboarding banner and its buttons are English-only (`ChatPage.jsx:34-56`: "KrishiBondhu can read replies aloud", "Enable", "Dismiss"), despite Bengali being the default language.
- Voice input and read-aloud are real affordances, but read-aloud prominence depends on a one-time banner and per-message controls rather than a persistent, predictable setting.

### 2.4 Trust, provenance and feedback

- The SSE stream emits `citation` and `tool` events with real scores and provenance flags (`backend/app/api/endpoints/chat_stream.py:8-48`); the orchestrator attaches `trust_level`, `authority`, `region` and `season` to sources (`backend/app/intelligence/orchestrator.py`, `_retrieve_sources`).
- The farmer chat shows citations and tool traces, and now has thumbs up/down with a reason form (`ChatPage.jsx:235-238, 506, 743-805`). Feedback is stored with the question, answer and cited sources (`backend/app/api/endpoints/feedback.py:48-73`) and appears in the Studio feedback queue.
- However, `trust_level`/`authority`/`region`/`season` are **not rendered in the farmer citation UI** (grep finds no use in `ChatPage.jsx`). The metadata is captured but not shown where it would help a farmer decide whether to trust an answer.
- Confidence is a heuristic score computed in code (`orchestrator.py`, `_confidence`: base 0.6, +0.1 for context, +0.05 per called tool, capped 0.95). It is not calibrated against outcomes, so presenting it as a percentage would overstate certainty.

### 2.5 Offline behaviour

- `OfflineBanner` only listens to `online`/`offline` events (`frontend/src/hooks/useOffline.js`), and IndexedDB is used only for emergency reports (`frontend/src/utils/emergencyDb.js:22-34`). There is no general outbox for chat, diary or feedback.
- The README claims "Seamless synchronization for remote areas via IndexedDB queuing" (`README.md:114`), which overstates what the code does.
- The banner uses `animate-in slide-in-from-top` (`OfflineBanner.jsx`), utilities from the `tailwindcss-animate` plugin, which is not installed (`frontend/tailwind.config.js:77`, `plugins: []`). The animation classes are dead.

### 2.6 Accessibility

Verified from code:

- A skip link to `#main-content` now exists (`AppLayout.jsx:9-16`), and a global `:focus-visible` ring is defined (`frontend/src/index.css:21-23`). These are genuine improvements.
- The compact language switch is `px-2 py-1 text-xs`, roughly a 28px-high target (`LanguageSwitcher.jsx`). The top-bar account button is `h-9 w-9` (36px) in the current Navigation. Both are below the 48px farmer target.
- Contrast ratios **calculated from the declared hex values** (WCAG formula; not browser-measured):
  - `text-tertiary #8A919C` on paper `#F7F5F0`: **2.92:1** (fails 4.5:1 normal text, fails 3:1 large text).
  - `text-tertiary` on white: **3.18:1** (large text only).
  - Tailwind `slate-400` on white (used for studio helper text): **2.56:1**.
  - White on `primary-light #40916C` (primary button hover): **3.83:1** (fails normal text).
  - `accent #D4A017` as text on white: **2.38:1** (must never be body text).
  - White on `primary #2D6A4F`: **6.39:1** (passes); `text-secondary #5B6472` on paper: **5.49:1** (passes).
- No keyboard-only pass is recorded anywhere in the repo; the existing audit explicitly says it was not completed (`docs/independent-audit/UX_UI_AUDIT.md:63`).
- Emoji remain the sole visual for several actions and states (Planner, Tips, Emergency, Chat tool chips), even though a proper stroke icon set now exists (`frontend/src/components/ui/Icons.jsx`). Emoji vary by OS and cannot inherit colour or stroke weight.

### 2.7 Visual identity and design-system drift

- The farmer palette is distinctive and coherent: warm paper, deep green, turmeric accent (`tailwind.config.js:6-40`). The Studio now uses the same tokens (`StudioLayout.jsx:89-94`) instead of the earlier slate/emerald skin.
- Three overlapping styling systems coexist: the Tailwind token theme, legacy component classes in `index.css` (`.btn-primary`, `.card`, `.badge`, `.input-field`, lines 38-79), and the new React primitives (`frontend/src/components/ui/index.jsx`, 18 primitives). Page-specific CSS still hard-codes hex values (diary and TTS blocks in `index.css:127-453`), and a decorative gradient helper `.brand-gradient` remains at `index.css:88-93`.
- Type scale tops out at `body` 15px (`tailwind.config.js:49`). For Bengali, whose conjuncts and x-height differ from Latin, 15px is small for a farmer-facing default.

---

## 3. Findings, ranked

| # | Severity | Finding | Evidence |
|---|---|---|---|
| 1 | High | The farmer surface is still feature-shaped, not loop-shaped; "My Farm" has no farm object and "Help" has no expert path | `App.jsx:84-98`, `FieldHubPage.jsx`, `ProfileHubPage.jsx` |
| 2 | High | Studio mobile navigation hides 9 of 17 destinations | `StudioLayout.jsx:157` |
| 3 | High | Language behaviour is inconsistent across clients and hard-coded strings | `api.js:33` vs `studioApi.js:26`; `Navigation.jsx`; `ChatPage.jsx:34-56` |
| 4 | High | Contrast failures in secondary/tertiary text and primary-button hover | Calculated ratios in §2.6 |
| 5 | Medium | Trust metadata is collected but not shown to farmers | `orchestrator.py` vs `ChatPage.jsx` |
| 6 | Medium | Offline claim exceeds implementation | `README.md:114`, `useOffline.js`, `emergencyDb.js` |
| 7 | Medium | 36px/28px controls below the 48px target | `Navigation.jsx`, `LanguageSwitcher.jsx` |
| 8 | Medium | Three styling systems and hard-coded page CSS cause visual drift | `index.css`, `components/ui/index.jsx`, `tailwind.config.js` |
| 9 | Low | Stale in-code comments contradict shipped behaviour | `ChatPage.jsx:63-67` |
| 10 | Low | Emoji used as the only icon in several flows | `PlannerPage.jsx`, `TipsPage.jsx`, `EmergencyPage.jsx` |

---

## 4. Recommendations

These are proposals, not implemented facts.

### 4.1 Make the five loops the only farmer IA

- **Ask:** keep one chat entry; add a short/long answer control and a persistent "read aloud" toggle. Surface citation trust chips (authority, region, season, trust level) in the source sheet.
- **Today:** one prioritised list, not seven equal cards. Order: urgent alerts → today's weather/irrigation action → seasonal tip → market flash. Each item has one verb.
- **My Farm:** introduce a minimal farm profile (district, crops, land size, plots) as the anchor; move diary, planner, soil and water under it as tools.
- **Market:** keep prices/trends; state explicitly that transaction surfaces are deferred so the loop does not feel broken.
- **Help/Expert:** give the emergency surface a sibling: "ask an expert" queue with status and follow-up. Until a human is available, route to DAE contact details and make that routing visible.

### 4.2 Fix language and voice consistency

- One language source of truth in the API client core; both clients must send the same value.
- Move all visible strings into `bn.json`/`en.json`; the TTS banner is the first candidate.
- Keep Bengali as the default but never mix scripts within one component.

### 4.3 Accessibility baseline before new features

- Raise tertiary text to at least 4.5:1 on its actual background (darken `text-tertiary` or reserve it for large text only).
- Change the primary-button hover to a darker green, not `primary-light`, so white text stays ≥4.5:1.
- Never use turmeric as text on white; use it for fills, rules and highlights only.
- Make every primary farmer control ≥48px; compact controls may be 44px only when they are secondary.
- Replace remaining emoji-only affordances with the icon set; keep emoji for crop identity and celebration.
- Run one keyboard-only pass and one screen-reader pass; record the results instead of claiming them.

### 4.4 Studio usability

- Collapse to 6 primary destinations (Overview, Knowledge, Playground, Evaluate, Agents, Settings) with detail pages underneath; keep the full link list in a command palette or "all sections" sheet.
- Replace `window.prompt`/`alert` with the shared dialog and toast primitives.
- Explain each concept in one sentence at the point of use ("A knowledge base is a reviewed collection of sources…"), not only in an overview checklist.
- Add breadcrumbs and a persistent workspace context in page headers.

### 4.5 Success measures to define (not yet measured)

- Time to first useful answer for a new farmer (target to be set after a baseline study).
- Share of Ask sessions with a citation opened.
- Feedback rate and share of "down" items resolved within a review cycle.
- Studio task completion: create KB → ingest → retrieve → evaluate, measured with first-time users.
- Accessibility: zero contrast failures on the audited palette; 100% of primary controls ≥48px.

---

## 5. Evidence gaps

- No moderated or unmoderated user testing was run for this audit; no farmer or curator was observed.
- Mobile was assessed from responsive code, not a device pass.
- Contrast ratios are computed from declared colours, not sampled from rendered pixels.
- No keyboard-only or screen-reader pass was completed.
- Bengali typography quality (weight rendering, line breaking) was not visually measured; all declared font weights point at the same woff2 file (`frontend/src/styles/fonts.css`), so actual weight rendering depends on the file being a variable font.
- Offline behaviour was read from code, not exercised on a flaky connection.
