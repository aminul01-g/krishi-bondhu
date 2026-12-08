# Independent Transformation Report — Krishi Bondhu Audit & Elevation

Date: 2026-12-07 · Branch: `mission/transformation` (uncommitted working tree preserved throughout)
Companion docs: `docs/independent-audit/` (implementation, strategy, architecture, UX/UI,
user-experience findings, AI/RAG quality, security/reliability, opportunities, final assessment).

## Original product weaknesses (top findings)
1. **Farmer chat ignored the user’s own Studio provider** — answered “set API keys in the
   environment” even with a working Groq connection. The two halves of the product were disconnected.
2. **Fake weather data presented as live** — empty NASA POWER responses became `0.0` readings
   labeled `nasa_power`; tool evidence leaked Python dict reprs into farmer UI.
3. **Bengali-first in name only** — Bengali questions answered in English (UI header won).
4. **Session fragility** — any transient auth-check failure permanently logged users out;
   stale cross-account workspace ids made the entire Studio 404 with empty dropdowns.
5. **Dashboard crash** on load (missing export) — the first screen after login was an error boundary.
6. **Broken dependency pins** — locked CrewAI 0.28.8 cannot import the app (code targets ≥1.x);
   `uv lock` was unsatisfiable. The documented install path did not work.
7. **Unreadable AI output** — raw markdown and raw token JSON dumps in chat/traces.
8. **Stale ingestion UX** — async jobs completed server-side while the KB page showed “0 chunks”
   until manual refresh; farmer chats left no traces at all.
9. **Race-prone job claiming** and an SQL-interpolating legacy vector helper.

## Critical architectural findings
- Modular monolith is the right shape; `main.py` (1,000+ lines, inline endpoints) and the
  **triple LLM stacks** (env provider, services/llm, CrewAI adapter) are the coupling debt.
- RAG ranking is Python-side over canonical JSON vectors (pgvector mirror exists but unused
  for ranking) — correct at demo scale, not a pgvector-scale design yet.
- CrewAI persona agents remain a parallel, tool-less explanation path next to the real tool registry.
- Postgres-only paths (pgvector/PostGIS) have no CI coverage; SQLite/Postgres parity is by discipline, not by test.

## Product strategy findings
Three audiences, one funnel, no intent fork. Developer value is real today; farmer value was
undermined by coherence bugs (now fixed); organisation features are templates, not yet a product.
Recommendation: farmer-first headline promise, Studio as power tool, expert-reviewed packs as the moat
(see `PRODUCT_STRATEGY_AUDIT.md` / `PRODUCT_OPPORTUNITIES.md`).

## UI/UX findings (summary)
Farmer identity strong; Studio competent-but-generic; 16 destinations need the new
getting-started checklist; onboarding lacks an intent fork; mobile studio nav functional but
cramped; accessibility pass incomplete. Live-found blockers (crash, logout loop, empty studio,
raw markdown/JSON, stale jobs, dead trace links) are all fixed and browser-verified.

## Major redesign decisions made this cycle
- **Coherence over features:** farmer generation now resolves the workspace default chat model
  (Studio BYOK) with env fallback; Bengali script detection beats the English UI header;
  farmer runs are traced like playground runs.
- **Honesty fixes:** all-zero NASA data → labeled climate fallback; token/cost display only
  when genuinely known; proxies labeled as proxies in evaluation.
- **Self-healing session/workspace handling** instead of silent dead-ends.
- **Dependency repair:** CrewAI `>=1.0,<2` (+ lockfiles regenerated; unused `crewai-tools` dropped)
  so the documented install path works again.
- **Hardening:** per-route rate limits on sensitive studio endpoints, atomic worker claiming,
  SQL identifier allowlist, base-URL/API-key whitespace validation.

## Implemented improvements (grouped)
- **Backend:** workspace-LLM farmer synthesis (+ traces), Bengali language routing, weather
  empty-data guard, tool-summary formatting, URL/key sanitisation, rate limits, atomic job
  claim, vector-utils allowlist, CrewAI pin/lockfile repair, missing `calendar` import.
- **Frontend:** dashboard crash fix, session-token hardening, stale-workspace self-healing
  (+ login/logout clearing), markdown rendering, token formatting, KB auto-polling,
  overview get-started checklist, provider-test success notice, “Make default” model action,
  trace deep-link fix, env-configurable Vite proxy target.
- **Tests:** +1 orchestrator language test, +3 token-formatter tests; full suites green (below).

## New capabilities (actually new this cycle)
Farmer chats served by Studio providers with observability; Bengali-script language routing;
guided first-run checklist; live-verified Groq discovery/chat in the demo workspace;
controlled RAG baseline harness + saved evidence (`evidence/rag_baseline.json`).

## Testing results (actual executions)
- Backend: **145 passed** (`pytest`, incl. platform journey, provider contracts, intelligence,
  agent fallbacks, security config). One pre-existing weather NameError found & fixed en route.
- Frontend: **12 passed** (vitest), production build ✅, ESLint **0 errors** (13 pre-existing
  warnings in farmer files).
- Live acceptance (browser, real Chrome): register/login, Groq connect+discovery (11 models),
  model defaults, KB create, async ingestion (auto-polled), retrieval inspection,
  grounded Groq chat with citations + trace deep-link, farmer Bengali chat (Bengali answer,
  safety notes, honest weather), overview checklist rendering. Rounds: R0 prior walkthrough,
  R1 new-user blockers, R2 developer journey, R3 post-fix farmer + failure/recovery, R4 regression suites.
- RAG baseline (controlled, 8 judged queries, top-3): dense/hybrid hit-rate **0.875** (MRR 0.67),
  BM25/keyword **0.5** — with labeled mock-hash embeddings; see AI_RAG_QUALITY_AUDIT.

## Remaining limitations
Mobile device pass and keyboard/screen-reader pass not completed; pgvector-native ranking and
Postgres CI absent; no LLM-judge/reranker providers/streaming in Studio; farmer image-diagnosis
accuracy unmeasured; legacy stacks (`main.py` monolith, triple LLM layers, CrewAI personas,
mock `task_worker`, one-shot legacy conversations) documented but not removed; Docker images
not built in the audit environment (daemon unavailable — compose config validated);
multi-replica worker needs lease expiry before scale-out.

## Final assessment
See `docs/independent-audit/FINAL_ASSESSMENT.md` for the scored before/after table with evidence.
Bottom line: the seams that made the product feel broken or dishonest in real use are fixed and
verified live; the remaining work is product-depth (farmer-first redesign, semantic RAG at scale,
expert content) rather than repair. Scores are deliberately capped — existence was never counted as quality.

## Round 2 — Farmer-first redesign & deepening (2026-12-07)

Baseline committed first (`307d801`), Round-1 evidence frozen, before/after screenshots captured
(`docs/independent-audit/evidence/screenshots/`).

**Shipped:**
- **Intent fork** (`users.intent` + migration `0016`, `PATCH /api/auth/me/intent`): registration
  asks farmer/builder/organization up front; builders skip the farmer-profile steps entirely;
  null-intent existing users get a one-time fork page; builders land in Studio, farmers in the
  Bengali-first home. Verified live end-to-end (fork → persisted intent → dashboard).
- **Seasonal advisory card** on the farmer dashboard from a pure, tested util
  (`seasonalAdvisory.js`) — calendar guidance explicitly labeled as a guide, next to (not
  instead of) the live-weather card with its own provenance.
- **Image-question coherence (BUG-18):** `/api/upload_image` now answers via the intelligence
  orchestrator (workspace LLM, tools, safety guard) with the CrewAI path as fallback only;
  responses carry sources/confidence. Live-verified Bengali guidance with uncertainty copy.
- **Mobile overflow fix (BUG-19):** Studio Playground no longer overflows at 390px (631px → 386px).
- **Hardening carried over:** rate limits, atomic job claim, SQL allowlist (Round-1 audit §7).

**Measured:**
- RAG baseline v2 with local multilingual MiniLM vs hash/BM25/hybrid on a graded set —
  see `AI_RAG_QUALITY_AUDIT.md` Round-2 section + `evidence/rag_baseline_r2.json`.
- Mobile viewport probes (farmer chat/dashboard/overview clean at 390px; providers table
  scrolls internally by design), before/after screenshots for redesigned surfaces.
- Suites: backend 145+ passing incl. intent/language tests; frontend 15 passing incl.
  seasonal-advisory unit tests; ESLint 0 errors.

**Deferred with reasons:** Postgres/pgvector-native ranking + CI (no Docker daemon in this
environment — migration/SQL reviewed, integration unverified); full device/a11y pass
(viewport/emulation done, hardware/screen-reader not); legacy-stack removal (documented debt).
