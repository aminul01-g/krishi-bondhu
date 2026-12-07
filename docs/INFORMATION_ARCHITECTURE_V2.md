# Information Architecture V2

**Status:** Proposal.
**Scope:** What exists where, what the user should be able to find, and how the product is organised after the reassessment.
**Evidence:** `frontend/src/App.jsx`, `frontend/src/components/layout/Navigation.jsx`, `frontend/src/components/layout/StudioLayout.jsx`, `frontend/src/pages/`, `backend/app/main.py` (router mounts), `docs/independent-audit/UX_UI_AUDIT.md`.

> **Snapshot note:** the working tree was mid-reassessment during this audit. Route counts below are from the state read: 12 farmer routes and 16 Studio routes in `App.jsx`.

---

## 1. Principles

1. **Two audiences, two front doors, one account.** A farmer lands in a Bengali mobile app; a builder/curator lands in a denser Studio. Neither should have to discover the other's chrome.
2. **The farmer surface is five loops, not a feature list.** Ask, Today, My Farm, Market, Help/Expert. Anything that does not serve one of those is deferred.
3. **The Studio is knowledge operations, not a generic AI dashboard.** Its primary object is a reviewed, attributed agricultural source; models and providers are infrastructure underneath it.
4. **One object, one home.** A document lives in a knowledge base; a question lives in Ask; a job appears where the thing it processes lives, not in a separate "Jobs" destination.
5. **Progressive disclosure.** A farmer sees an answer and its sources; a curator can open chunk scores, traces and model IDs. Depth is available, never mandatory.
6. **Bengali labels are canonical on the farmer surface.** English is a secondary locale. Studio is English-first with Bengali content previews.

---

## 2. Current IA (observed)

### Farmer (`/app`, 12 routes)
`dashboard · chat · market · diary · tips · emergency · soil · water · planner · field · profile · profile/edit`

- Bottom tabs: Today (`dashboard`), Ask (`chat`), Farm (`field`), Market (`market`), Me (`profile`) — `Navigation.jsx`.
- Diary, Tips, Emergency, Soil, Water and Planner are reachable only from hub pages (Field Hub tool grid, Profile links) or direct URLs.
- Community, Marketplace, Traceability, Sustainability and Finance pages were removed from routing in the working tree; their backend routers are still mounted in `backend/app/main.py`.
- Profile Hub links to community/marketplace/traceability/tips (`ProfileHubPage.jsx:8-13`) were reduced in the working tree; the page remains the catch-all "Me" destination.

### Studio (`/studio`, 16 routes)
`overview · playground · conversations · providers · models · knowledge · knowledge/:id · knowledge-documents · rag · retrieval · evaluation · feedback · agents · workflows · traces · analytics · settings`

- Sidebar: 17 links in 8 groups (Workspace, Knowledge Operations, RAG Engineering, AI Infrastructure, Agents & Automation, Observability, Farmer Product, Settings) — `StudioLayout.jsx:9-44`.
- Mobile: only the first 8 links are exposed as pills (`StudioLayout.jsx:157`).
- No breadcrumbs; detail pages are reachable only through their list page.

### Onboarding
- Register/login → intent fork (farmer / builder / organisation) → farmer dashboard or Studio (`IntentForkPage.jsx`).
- Organisation intent routes to the farmer dashboard, not to a shared knowledge-ops landing.
- The intent fork now exists; it was a recommendation in the previous audit. Its default selection is Farmer.

---

## 3. Problems with the current IA

| Problem | Evidence | Consequence |
|---|---|---|
| Farmer nav promises 5 loops but the app has 12 destinations | `Navigation.jsx` vs `App.jsx:84-98` | Users cannot predict where a feature lives; hub pages become junk drawers |
| "My Farm" is a map + dealer list + tool grid | `FieldHubPage.jsx` | There is no representation of the farmer's own land, crops or plots |
| Help has no expert path | Emergency page + Tips only | The most trust-critical loop dead-ends at a phone number |
| Market stops at information | Marketplace deferred | The loop has no next step; this must be explained in the UI |
| Studio has 17 top-level links | `StudioLayout.jsx:9-44` | New users cannot tell "Knowledge Bases" from "Documents & Jobs" from "RAG Studio" |
| Mobile Studio hides 9 links | `StudioLayout.jsx:157` | Half the product is unreachable on a phone |
| Knowledge review is buried in a KB detail page | `KnowledgeBaseDetailPage.jsx` | Curators have no queue of work |
| Missing redirects for removed pages | Removed routes fall to `*` → `/` | Old links silently dump users on the landing page |
| Two design languages | Farmer vs Studio history | Feels like two products stapled together (now converging) |

---

## 4. Target IA

### 4.1 Farmer: the five loops

```
/app
├── Today            /app/today
│   ├── weather + irrigation action
│   ├── urgent alerts
│   ├── seasonal advisory
│   └── market flash
├── Ask              /app/ask
│   ├── conversation (text · voice · photo)
│   ├── sources sheet
│   └── feedback
├── My Farm          /app/farm
│   ├── farm profile (district, crops, land)
│   ├── plots (optional in v1)
│   ├── diary          /app/farm/diary
│   ├── planner        /app/farm/planner
│   ├── soil           /app/farm/soil
│   ├── water          /app/farm/water
│   └── nearby dealers /app/farm/dealers
├── Market           /app/market
│   ├── crop prices + trend
│   └── (deferred: buy/sell, listings)
└── Help             /app/help
    ├── emergency      /app/help/emergency
    ├── expert request /app/help/expert
    ├── advisory feed  /app/help/tips
    └── DAE contacts   /app/help/contacts
```

**Tab labels (Bengali canonical):** আজ · জিজ্ঞাসা · আমার খামার · বাজার · সহায়তা.

**What each loop must answer:**
- Today: "What needs my attention in the next 24 hours?"
- Ask: "Give me an answer I can act on, with sources I can open."
- My Farm: "What do I have, what did I do, what should I do next?"
- Market: "What is my crop worth, and should I sell now?"
- Help: "Who can help me when the app cannot?"

### 4.2 Deferred and removed surfaces

| Surface | Decision | IA treatment |
|---|---|---|
| Community | Deferred | Remove from nav and links; keep backend router quarantined behind a flag or delete in a later PR |
| Marketplace | Deferred | Remove from nav; keep the Market loop informational and say so |
| Traceability | Deferred | Remove from nav; no batch UI until the supply-chain partner surface exists |
| Sustainability | Deferred | Remove from nav; carbon data can live in Studio analytics |
| Finance / credit | Deferred | Remove from nav; do not tease credit, insurance or subsidies in the farmer shell |

Removed routes must redirect explicitly to the nearest surviving loop (e.g. `/app/community` → `/app/help`), not to `/`.

### 4.3 Studio: knowledge operations

Six primary destinations, with detail pages underneath:

```
/studio
├── Overview        /studio                 first-run checklist, workspace health
├── Knowledge       /studio/knowledge
│   ├── bases        /studio/knowledge                    list
│   ├── base         /studio/knowledge/:kbId              metadata · documents · review · evaluation
│   ├── document     /studio/knowledge/documents/:docId   chunks · versions · review status
│   ├── review queue /studio/knowledge/review              pending documents, rejected items
│   └── feedback     /studio/knowledge/feedback            farmer ratings, resolution
├── Ask             /studio/playground
│   ├── conversations /studio/playground/conversations
│   └── retrieval     /studio/retrieval
├── Evaluate        /studio/evaluation
├── Automate        /studio/automate
│   ├── agents        /studio/automate/agents
│   └── workflows     /studio/automate/workflows
├── Operate         /studio/operate
│   ├── models        /studio/operate/models
│   ├── providers     /studio/operate/providers
│   ├── rag configs   /studio/operate/rag
│   ├── traces        /studio/operate/traces
│   └── analytics     /studio/operate/analytics
└── Settings        /studio/settings       workspace · members · security
```

Rules:
- A knowledge base detail page is the single place to see a source's metadata, documents, review state, evaluation and feedback.
- "Documents & Jobs" stops being a separate destination; jobs appear inline with the document or knowledge base they belong to.
- "Models" and "Providers" stay separate only if the pages explain the distinction; otherwise alias to one page (the current route alias already hints at this).
- The Farmer Product links (`/app/chat`, `/app/dashboard`) leave the Studio sidebar; cross-surface links belong in the account menu.
- All 17 destinations must be reachable on mobile through a "All sections" sheet or command palette.

---

## 5. Route map

| Current | Target | Action |
|---|---|---|
| `/app/dashboard` | `/app/today` | Rename + redirect; refocus on daily actions |
| `/app/chat` | `/app/ask` | Rename + redirect |
| `/app/field` | `/app/farm` | Rename; split dealers out of the farm landing |
| `/app/market` | `/app/market` | Keep |
| `/app/profile` | `/app/help` or account menu | Split: personal data under account, help links under Help |
| `/app/profile/edit` | account sheet | Move to dialog/sheet |
| `/app/diary` | `/app/farm/diary` | Nest |
| `/app/planner` | `/app/farm/planner` | Nest |
| `/app/soil` | `/app/farm/soil` | Nest |
| `/app/water` | `/app/farm/water` | Nest |
| `/app/emergency` | `/app/help/emergency` | Nest |
| `/app/tips` | `/app/help/tips` | Nest |
| `/app/community` | `/app/help` | Removed → redirect |
| `/app/marketplace` | `/app/market` | Removed → redirect |
| `/app/traceability` | `/app/farm` | Removed → redirect |
| `/app/sustainability` | `/app/farm` | Removed → redirect |
| `/app/finance` | `/app/farm` | Removed → redirect |
| `/studio/knowledge-documents` | `/studio/knowledge/:kbId` | Merge |
| `/studio/rag` + `/studio/retrieval` | `/studio/retrieval` or `/studio/operate/rag` | Merge config + inspector |
| `/studio/agents` | `/studio/automate/agents` | Group |
| `/studio/workflows` | `/studio/automate/workflows` | Group |
| `/studio/providers` + `/studio/models` | `/studio/operate/*` | Group, consider merge |
| `/studio/traces` + `/studio/analytics` | `/studio/operate/*` | Group |
| `/studio/feedback` | `/studio/knowledge/feedback` | Move under knowledge |

Maintain redirects for one release cycle; log usage before deleting.

---

## 6. Navigation model

- **Farmer:** bottom tabs for the five loops; top bar with current section, language, and account. Sub-pages use a back arrow + title, not tabs.
- **Farmer hub pages:** each loop landing is a task list, not a grid of icons. Max 6 primary actions, ordered by urgency.
- **Studio:** persistent sidebar from `md`; on mobile, a sheet listing all groups. Breadcrumbs on every detail page: `Knowledge / Rice Advisory / Stem-borer.pdf`.
- **Cross-surface:** a single "Open farmer app" / "Open Studio" entry in the account menu, not in the primary nav.
- **Global:** command palette in Studio (`Ctrl/Cmd+K`) for destinations and objects; search field in Knowledge.

---

## 7. Naming

| Concept | Farmer label (bn) | Studio label (en) |
|---|---|---|
| Ask | জিজ্ঞাসা | Ask / Playground |
| Today | আজ | Overview |
| My Farm | আমার খামার | Farmer product / Farm profile |
| Market | বাজার | Market data |
| Help | সহায়তা | Support / Expert desk |
| Knowledge base | জ্ঞানভাণ্ডার (expert-facing only) | Knowledge base |
| Source | উৎস | Source / Document |
| Reviewed | পর্যালোচিত | Published / Verified |
| Feedback | মতামত | Farmer feedback |

Do not use the same English technical term for two objects (e.g. "source" for both a document and a citation chunk).

---

## 8. States and edge cases

- **First run (farmer):** intent fork → district/crops (2 fields, skippable) → Today with one highlighted action.
- **First run (builder):** intent fork → Studio Overview checklist (provider → model → KB → document → retrieve → evaluate).
- **Empty:** every loop landing explains what will appear and the one action that creates it.
- **Offline:** banner plus explicit "queued" state for any action that will retry; no silent loss.
- **Unauthenticated:** public landing + onboarding; deep links return to the requested route after login.
- **Removed route:** redirect to the nearest loop, never to `/`.
- **Expert request unavailable:** show DAE contacts and office hours instead of an empty queue.

---

## 9. Migration sequence

1. Add redirects and remove deferred links (no visual work).
2. Introduce the new farmer shell (five loops) behind the existing routes; rename one loop at a time.
3. Split Field Hub into farm landing + dealers.
4. Add Help/Expert queue (even if manual triage initially).
5. Restructure Studio navigation and merge documents/jobs into knowledge bases.
6. Add the review queue and feedback resolution as knowledge-operations pages.
7. Retire old routes after telemetry shows no traffic.

---

## 10. Open questions

- Does "Me" survive as a tab, or does account move to the top bar so Help becomes the fifth tab? Recommended: Help in the tab bar, account in the top bar.
- Are plots real objects in v1, or is a single farm profile enough? Recommended: farm profile first, plots only when diary/planner can attach entries to them.
- Is the Studio a single product for both AI builders and agricultural organisations, or should the "Knowledge Operations" and "Model Infrastructure" audiences get separate first-run paths? Recommended: one Studio, role-aware Overview.
- Do we keep `conversations` as a Studio destination, or is it a tab inside the Playground? Recommended: tab inside Playground.
