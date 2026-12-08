# Design System V2 — "Field Almanac"

**Status:** Proposal. This document specifies the target system; it does not claim that every token is implemented.
**Scope:** Farmer app (`/app`) and Studio (`/studio`). One system, two densities.
**Baseline read:** `frontend/tailwind.config.js`, `frontend/src/index.css`, `frontend/src/components/ui/index.jsx`, `frontend/src/components/ui/Icons.jsx`, `frontend/src/components/layout/`.

---

## 1. Direction

**Field Almanac:** a printed agricultural handbook that happens to be interactive.

- **Warm paper, not white dashboards.** The canvas is `#F7F5F0`; white is reserved for raised content.
- **Deep field green carries structure.** Navigation, primary actions, headings.
- **Turmeric is a highlighter, never ink.** Fills, rules, badges, focus accents; never body text on light surfaces.
- **Bengali is the first script, not a translation layer.** Type, line height and truncation are chosen for Bengali conjuncts before Latin.
- **Calm and trustworthy.** No decorative gradients, no glassmorphism, no neon. Uncertainty and provenance are visible, not hidden.
- **Studio is the same almanac, denser.** A "lab notebook" variant: smaller type, tighter rows, tabular numerals, monospace for identifiers and scores. Not a second brand.

The current tree already moves in this direction: warm palette, stroke icon set, shared primitives, token-based Studio shell. This spec closes the remaining gaps and defines the rules so the system stops drifting.

---

## 2. Colour

### 2.1 Primitives

| Token | Value | Notes |
|---|---|---|
| `paper` | `#F7F5F0` | App canvas |
| `surface` | `#FFFFFF` | Cards, sheets, inputs |
| `surface-sunken` | `#F0EDE6` | Wells, code blocks, inert areas |
| `border` | `#E2DED4` | Default hairline |
| `border-strong` | `#C9C3B4` | Inputs, dashed empty states |
| `ink-900` | `#1A1A2E` | Primary text |
| `ink-600` | `#5B6472` | Secondary text |
| `ink-400` | `#8A919C` | Disabled / large-only tertiary |
| `green-50…900` | existing scale | `500 #40916C`, `600 #2D6A4F`, `800 #1B4332` |
| `turmeric-500` | `#D4A017` | Attention fill |
| `turmeric-700` | `#A87B0C` | Turmeric text on light (use sparingly) |
| `turmeric-300` | `#E9C46A` | Soft highlight |
| `red-600` | `#C1332F` | Danger |
| `amber-700` | `#B26A00` | Warning |
| `blue-700` | `#2B5C8A` | Info |
| `soil` | `#8B6914` | Earth/agri domain |
| `sky` | `#90C2E7` | Weather domain |

### 2.2 Semantic roles

| Role | Token | Rule |
|---|---|---|
| Canvas | `bg.canvas` → paper | Full-page background |
| Raised | `bg.surface` → white | Cards, dialogs, inputs |
| Inverse | `bg.inverse` → green-800 | Rare dark blocks (hero, empty art) |
| Primary text | `text.primary` → ink-900 | 15.66:1 on paper |
| Secondary text | `text.secondary` → ink-600 | 5.49:1 on paper; the minimum for helper text |
| Tertiary text | `text.tertiary` → ink-400 | **2.92:1 on paper** — large text (≥24px) or disabled states only |
| Inverse text | `text.inverse` → white | On green-600+ only |
| Link | `text.link` → green-700 | Underline on hover/focus |
| Brand fill | `action.primary` → green-600 | White text passes (6.39:1) |
| Brand hover | `action.primary-hover` → green-700 | Do **not** hover to green-500; white on `#40916C` is 3.83:1 |
| Brand subtle | `action.subtle` → green-50 | Selected nav, chips |
| Attention | `accent.attention` → turmeric-500 | Fill/indicator only; never small text |
| Attention ink | `accent.ink` → turmeric-700 | Only for ≥16px semibold labels |
| Success | `status.success` → green-600 / green-50 | Text on light uses green-800 |
| Warning | `status.warning` → amber-700 / `#FFF3DC` | |
| Danger | `status.danger` → red-600 / `#FBE9E7` | |
| Info | `status.info` → blue-700 / `#E7F0F8` | |
| Focus ring | `focus` → green-500 at 60% | 2px ring + 2px offset on paper |

**Contrast rules (calculated from hex values, WCAG formula):**
- Any text below 18px must be ≥4.5:1 against its actual background.
- `ink-400` must not be used for captions or hints; use `ink-600`.
- Turmeric must not be text on white (`#D4A017` = 2.38:1).
- White text on green is allowed only on green-600 or darker.

**Dark mode:** not part of V2 launch. The current Studio uses 70 `dark:` utilities that follow the OS by default while the farmer palette has no dark values, producing a half-dark product. Decide explicitly: either ship a complete dark theme later or remove the `dark:` variants now. Recommended: light-only V2, remove partial dark classes.

---

## 3. Typography

**Families** (self-hosted only; no Google Fonts CDN):
- `font-bengali`: "Noto Sans Bengali", fallback system Bengali.
- `font-latin`: "Inter", fallback system sans.
- `font-sans`: Bengali-first composite (`Noto Sans Bengali` then `Inter`).
- `font-mono`: "JetBrains Mono" or system monospace for IDs, scores, code in Studio.

**Rules**
- Bengali content always uses `font-bengali`; English-only Studio chrome may use `font-latin`.
- Never truncate Bengali with `text-overflow` mid-conjunct where avoidable; prefer wrapping to 2 lines.
- Line height for Bengali is never below 1.6 at body sizes.
- Numerals: Bengali numerals (`০১২৩`) on the farmer surface; Latin numerals in Studio tables, model IDs, scores and code. Prices may use Bengali numerals with Latin in parentheses when precision matters.
- Fonts must be subset and self-hosted. All declared weights currently point to one woff2 per family (`frontend/src/styles/fonts.css`); verify the files are variable fonts before relying on 500/600/700 rendering.

### 3.1 Farmer scale

| Token | Size / line height | Weight | Use |
|---|---|---|---|
| `farmer-display` | 34 / 1.2 | 700 | Landing hero only |
| `farmer-h1` | 28 / 1.3 | 700 | Page title |
| `farmer-h2` | 22 / 1.4 | 700 | Section title |
| `farmer-h3` | 19 / 1.5 | 600 | Card title |
| `farmer-answer` | 18 / 1.8 | 400 | Chat answer body |
| `farmer-body` | 17 / 1.75 | 400 | Default body |
| `farmer-label` | 15 / 1.5 | 600 | Form labels, tabs |
| `farmer-caption` | 13 / 1.6 | 400 | Hints, timestamps |
| `farmer-micro` | 12 / 1.5 | 600 | Badges only |

### 3.2 Studio scale ("lab notebook")

| Token | Size / line height | Use |
|---|---|---|
| `studio-h1` | 22 / 1.3 | Page title |
| `studio-h2` | 17 / 1.4 | Section |
| `studio-body` | 14 / 1.6 | Default |
| `studio-label` | 13 / 1.5 | Form labels |
| `studio-caption` | 12 / 1.5 | Hints, table meta |
| `studio-micro` | 11 / 1.4 | Badges, uppercase group labels |
| `studio-mono` | 13 / 1.5 | IDs, scores, token counts |

Measure: 60–68 characters for farmer prose; 80 for Studio. Never full-width chat text on desktop.

---

## 4. Space, layout, shape

**Spacing scale (4px base):** `0, 2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64`.
- Farmer page gutter: 16px; section gap: 24px; card padding: 16px.
- Studio gutter: 24px (32 on ≥1280); section gap: 16px; card padding: 16px.

**Layout**
- Farmer: `max-width 640px`, single column, bottom bar 64px + safe-area inset, content bottom padding 96px.
- Studio: sidebar 256px fixed from `md` (768px); content `max-width 1200px`; mobile header with workspace select and a "All sections" sheet.

**Radius:** `xs 6`, `sm 8`, `md 12` (inputs/buttons), `lg 16` (cards), `xl 24` (sheets), `pill 999`.
**Border:** 1px default; 2px for selected and focus.
**Elevation:**
- `e0`: none (page sections).
- `e1`: `0 1px 2px rgba(26,26,46,.04), 0 4px 16px rgba(26,26,46,.05)` (cards).
- `e2`: `0 8px 24px rgba(26,26,46,.10)` (sticky bars, popovers).
- `e3`: `0 24px 48px rgba(26,26,46,.18)` (dialogs/sheets).
No gradient shadows, no glass blur except the existing sticky-bar translucency (may be removed for calm).

**Motion**
- `fast 120ms`, `base 180ms`, `slow 280ms`; easing `cubic-bezier(.16,1,.3,1)` for enter, `ease-in` for exit.
- Animate only `opacity` and `transform`. No layout animation. Respect `prefers-reduced-motion` (already global in `index.css:28-35`).
- Feedback: button press `scale(.98)` only; no bounce.

---

## 5. Icons

- 24px grid, stroke-based, `currentColor`, 1.8 default stroke, round caps/joins (`Icons.jsx` header rules).
- Sizes: 16 (inline/meta), 20 (buttons, tabs), 24 (standalone, empty states).
- Decorative by default (`aria-hidden`); pass `title` only when the icon is the sole content of a control that has no other accessible name.
- Never use an emoji as the only affordance for navigation or an action. Emoji are allowed for crop identity (`🌾`, `🥔`) and celebratory empty states.
- One icon per concept; do not draw a new icon when an existing one fits.
- Do not mix filled and stroke icons in the same surface.

---

## 6. Component inventory

Legend: **E** = exists in `components/ui/index.jsx`; **N** = needed; **P** = page-local today and should be promoted.

| Component | Variants / states | Notes |
|---|---|---|
| Button | primary, secondary, outline, ghost, danger, accent; sm/md/lg; loading, disabled | Farmer primary ≥48px (`lg`); Studio `md` 40px allowed |
| IconButton | ghost, secondary; sm/md | `label` required; min 44px farmer |
| Link | inline, standalone | Visible underline in prose |
| Card | static, interactive | `e1`; no nested cards |
| ListRow | default, with leading icon, trailing meta | Used by Today/My Farm |
| Badge | neutral, success, warning, danger, info, accent | Never colour-only: include text |
| TrustChip | official, verified, expert, community | New; authority + region/season in the tooltip/sheet |
| Field | label, hint, error, required | `htmlFor` mandatory |
| Input / Textarea / Select | default, focus, error, disabled | 48px farmer; `inputMode` for numbers |
| Checkbox / Radio / Switch | default, checked, disabled, error | New primitives |
| Tabs / Segmented | underline (farmer), pill (studio) | ARIA tablist |
| BottomNav | 5 items | Farmer only; active icon fill-lite |
| TopBar | farmer, studio | Title, language, account |
| Dialog | sm/md; destructive | Focus trap, `Escape`, `aria-modal` |
| BottomSheet | default, full-height | Mobile-first alternative to Dialog |
| Toast | success, error, info; auto-dismiss (errors persist) | `aria-live` polite |
| Alert | info, success, warning, danger; dismissible | Inline page-level |
| Banner | offline, TTS, install | Global, one at a time |
| Table | compact, comfortable; sortable; sticky header | Studio only |
| Pagination | page controls + count | |
| EmptyState | with icon, action | |
| Skeleton / Spinner | | Skeletons for content, spinner for actions |
| ProgressBar | primary, warning, danger; determinate | Job progress |
| Stat / KpiTile | default, success, warning, danger | Tabular numerals |
| ChartFrame | line, bar, sparkline | Title, legend, table fallback |
| ChatBubble | farmer, assistant; pending, error | Long answers get a short/long toggle |
| CitationChip | [n] + trust tone | Opens source sheet |
| SourceSheet | list, empty | Title, authority, region, season, score |
| FeedbackControl | thumbs up/down + reason sheet | Exists in ChatPage; promote |
| ConfidenceNote | low/medium/high | Qualitative only, never a fake percentage |
| FileUpload | idle, dragging, uploading, error | Type/size hints |
| JobRow | pending, running, done, failed; progress | Retry action |
| ReviewQueueItem | pending, approved, rejected | Studio knowledge ops |
| MetadataEditor | crop tags, region, season, authority, trust | Studio knowledge ops |
| CommandPalette | search + recent | Replaces long mobile nav |
| Tooltip | | Never the only source of information |

---

## 7. Patterns

### 7.1 Forms
- Label above the control; required marked with `*` plus an accessible "required"; hint below in `ink-600`; error replaces hint and is announced (`role="alert"`).
- Validate on blur and on submit, not on every keystroke. Show a summary at the top when a submit produces multiple errors.
- Farmer forms use 48px controls and a full-width primary action at the end. Destructive actions are never the default focus.
- Numeric fields set `inputMode="decimal"` or `"numeric"`; phone fields `inputMode="tel"`.
- Do not use placeholder as a label.

### 7.2 Tables (Studio)
- Wrapper with `overflow-x:auto`; sticky header; row height 44px compact / 52px comfortable.
- Numeric columns right-aligned with tabular numerals. Status is a Badge with text.
- Column priority: identity → status → time → actions. Hide low-priority columns below `md` rather than shrinking all of them.
- Every table has loading, empty and error states, and a visible total count.

### 7.3 Charts
- 2D only, no 3D, no gradients in the data area. Palette: green-600 primary, turmeric for attention, red for risk, blue for comparison.
- Axis labels in the user's language; farmer charts use Bengali numerals.
- Always provide a tooltip and a legend when more than one series. Provide a visually hidden table of the data for screen readers.
- Never truncate the y-axis to exaggerate change without an explicit note.

### 7.4 Dialogs and sheets
- Desktop: centred Dialog, max 480px. Mobile: BottomSheet.
- Always: title, focus trap, `Escape` and backdrop close (except destructive confirm), return focus to the trigger.
- Destructive confirmations name the object and the consequence, with a danger button ("Delete 3 documents"), never "OK".
- Replace `window.prompt`/`window.alert` (`StudioLayout.jsx:73,83`) with these primitives.

### 7.5 Notifications
- **Inline Alert** for page-level state that needs attention (failed load, permission, provider error).
- **Toast** for transient success and non-blocking info; errors that need action stay inline.
- **Banner** for global state (offline, TTS, install); at most one banner visible.
- **Job progress** lives next to the job, not in a toast.
- Never toast an error and also render it inline (double announcement).

### 7.6 Chat and answers
- Answer body at 18px/1.8, max 68ch. A "সংক্ষেপে / বিস্তারিত" (short/long) toggle for long answers.
- Citations are `[n]` chips; opening one shows title, authority, region, season, trust level and score.
- Read-aloud is persistent in the message actions, not a one-time banner.
- Feedback is always available after an answer; thumbs-down opens a reason sheet (wrong, unsafe, unclear, not local, other).
- Uncertainty language is part of the answer contract: "সম্ভাব্য" (likely), not false certainty.

### 7.7 Empty, loading, error
Every data surface defines all four states. Skeletons for content blocks; spinner only inside buttons. Errors say what failed and offer one retry action. Empty states say what will appear and how to create it.

---

## 8. Responsive behaviour

| Breakpoint | Width | Farmer | Studio |
|---|---|---|---|
| `xs` | 360 | Single column, 12px gutter | Not targeted |
| `sm` | 480 | 16px gutter | Single column |
| `md` | 768 | Content max 640 | Sidebar appears; two-column forms |
| `lg` | 1024 | Chat + source side panel | Content + optional inspector |
| `xl` | 1280 | Centred 640 | Content max 1200 |

- Farmer is mobile-first; desktop is a centred column, not a widened mobile app.
- Studio collapses its sidebar below `md`; the mobile header must expose **all** sections through a sheet or command palette (today only 8 of 17 pills are shown, `StudioLayout.jsx:157`).
- Tables scroll horizontally; never hide the only action column.
- Test at 360px, 768px, 1280px and at 200% zoom.

---

## 9. Accessibility rules

1. Text contrast ≥4.5:1 (≥3:1 for ≥24px or ≥18.66px bold); non-text UI ≥3:1.
2. Primary touch targets ≥48×48px on the farmer surface; ≥44px in Studio. Spacing between targets ≥8px.
3. Visible focus on every interactive element; the global `:focus-visible` ring stays.
4. Full keyboard operability: skip link (already present), logical tab order, no keyboard traps, `Escape` closes overlays.
5. Semantic HTML first: `button` for actions, `a`/`NavLink` for navigation, `nav`/`main`/`header`, one `h1` per page.
6. Every image has `alt`; decorative images are `aria-hidden`. Icon-only buttons have `aria-label`.
7. Forms: associated labels, `aria-describedby` for hints/errors, `role="alert"` for submitted errors.
8. Language: set `lang="bn"` on Bengali content blocks and `lang="en"` on English, so screen readers switch voice.
9. Never encode meaning in colour alone (badges always carry text; charts need patterns/labels).
10. Respect reduced motion and allow 200% text zoom without loss of content.
11. Charts and maps need a text alternative (list or table).
12. Test with one screen reader (NVDA or VoiceOver) and one keyboard-only pass before claiming compliance.

---

## 10. Content voice

- Bengali first, plain words, short sentences. One idea per sentence.
- Prefer "আপনার ধানে পোকা দেখা যাচ্ছে" over technical jargon; put the technical term in parentheses when needed.
- Never overstate: "সম্ভাব্য কারণ" (likely cause), "যাচাই করুন" (verify), "স্থানীয় কৃষি অফিসে যোগাযোগ করুন".
- No alarmist exclamation marks; urgency is expressed by ordering and explicit consequence.
- Every piece of advice that involves chemicals includes handling and verification notes (already enforced server-side by `app/services/agricultural_safety.py`).

---

## 11. Implementation plan

1. **Tokens:** move the palette, type, spacing, radii, shadows and motion to CSS custom properties in `frontend/src/styles/tokens.css`; map Tailwind to those variables. One source of truth.
2. **Primitives:** complete the inventory in `frontend/src/components/ui/` (Dialog, Sheet, Toast, Checkbox/Radio/Switch, Table, CitationChip, SourceSheet, FeedbackControl).
3. **Retire legacy:** remove `.btn-primary`, `.card`, `.badge`, `.input-field` from `index.css:38-79` once pages migrate; delete `.brand-gradient` (`index.css:88-93`); move page-specific diary/TTS CSS into components or delete it.
4. **Migrate surfaces:** farmer shell first (Today, Ask, My Farm, Market, Help), then Studio pages, one route per PR.
5. **Verify:** contrast script in CI over declared tokens; Playwright axe checks on the five farmer loops and Studio overview; manual keyboard pass recorded in the repo.
6. **Govern:** every new colour/size must be added as a token with a named role; no raw hex in page files.
