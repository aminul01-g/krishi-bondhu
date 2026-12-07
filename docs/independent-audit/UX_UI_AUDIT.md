# UX / UI Audit

Evidence: live browser use (desktop viewport) across farmer + studio surfaces in
Rounds 1–3, plus code inspection. Mobile was assessed from layout code/responsive
classes, not a device pass — flagged as a gap.

## Visual identity
- **Farmer app:** warm green/cream palette, Bengali typography, emoji-iconography.
  Distinctive and appropriate; the strongest identity in the product.
- **Studio:** generic slate/emerald SaaS. Competent but interchangeable with any AI
  dashboard template. Nothing says “agriculture” or “Bangladesh” once inside. This is
  acceptable for a dev tool, but the seam between the two identities (`/app` vs `/studio`)
  feels like two products stapled together — because, historically, they were.
- **Verdict:** farmer identity ✅, studio identity ⚠️ (professional but generic).

## Information architecture
- Studio sidebar groups are logical (Workspace / AI Infrastructure / Knowledge / RAG
  Engineering / AI Development / Observability / Agricultural Intelligence / Settings),
  but **16 top-level destinations** is a lot for a first-run user; several (“Models” vs
  “Providers & Credentials”, “RAG Studio” vs “Playground” vs “Retrieval Explorer”) need
  one-sentence explanations to disambiguate. The new **Get started checklist** on Overview
  (added this audit) mitigates first-run paralysis.
- Farmer bottom-tab bar (Home/Chat/Field/Market/Profile) is appropriately small.
- **Onboarding is the weakest IA point:** register → farmer dashboard error/landing with
  no intent fork (“I farm” vs “I build AI”). New studio users land in farmer chrome and
  must know to find “AI Studio”.

## Visual hierarchy & design system
- Studio pages share a consistent card/form/table vocabulary (Tailwind utilities copy-pasted
  per page — visually consistent, code-wise duplicated).
- Hierarchy problems observed live:
  - Token usage rendered as raw JSON (`{"queue_time":0.28,…}`) in chat + traces → fixed
    with `formatTokenUsage` (“313 prompt · 652 completion · 965 total tokens”).
  - Assistant markdown rendered as plain text with visible `**`/table pipes → fixed with
    `react-markdown` + table styling.
  - Tool evidence in farmer chat showed Python dict reprs → fixed server-side formatting.
  - Long raw error strings (e.g. provider errors truncated at 500 chars) dump into small
    red boxes; acceptable but could be summarised with a “details” disclosure.
- Empty states exist and copy is honest (“No data yet”, SSRF explanations). Loading states
  are spinners/text; ingestion previously required manual Refresh (auto-poll added).

## Usability (task-level)
| Task | Friction found |
|---|---|
| First login | Dashboard crashed (import bug) → error boundary only. Fixed. |
| Reload app | Silent logout (token wipe) → fixed to 401/403-only. |
| Connect provider | Dropdown empty due to stale workspace (fixed); no success feedback on test (added notice); pasted leading-space URL silently broke testing (server now strips/validates). |
| Set default model | No UI action (delete/recreate required) → “Make default” added. |
| Upload → see indexed | Manual refresh required; stale “0 chunks” → 3s auto-poll while active. |
| Read AI answer | Raw markdown/JSON dumps → fixed both. |
| Open a trace from chat | Deep link silently did nothing → fixed. |
| Farmer asks in Bengali | Answered in English (UI header wins) → script detection fixed; answer now Bengali. |
| Farmer asks anything (pre-fix) | “Set API keys in environment” dead-end → workspace Groq now serves farmer chat. |

## Responsive & accessibility
- Studio sidebar collapses to a select + chip row on mobile (functional, cramped);
  tables scroll horizontally (`min-w` + overflow-x) — usable but not designed-for-mobile.
- Farmer PWA is mobile-first by construction (bottom tabs, large targets) — the better
  responsive story of the two.
- A11y: forms mostly label-wrapped (good), icon buttons sometimes lack aria-labels
  (📎/🎙️ in farmer chat rely on title attributes), focus-visible states are Tailwind
  defaults (thin), color contrast of slate-400 helper text on white is borderline.
  No keyboard-only pass was completed — recorded as remaining work, not claimed.

## What “good” looks like next (prioritised, not implemented blindly)
1. Intent-fork onboarding + role-aware landing (farmer home vs studio overview).
2. Extract a real component library from the duplicated Tailwind patterns (buttons,
   fields, tables, badges already exist as strings in `ui.jsx` — finish the job).
3. Farmer chat: larger Bengali type scale option, answer summarisation (“short/long”
   toggle), read-aloud prominence, photo-first entry.
4. Studio: merge Models into Providers page permanently (route already aliases it);
   add breadcrumbs/workspace context in page headers; surface “estimated cost” only
   with pricing configured (already honest — keep).
5. Guided first-run wizard for the Studio checklist steps (the checklist is step 1).
