# User Experience Findings — Live Testing Rounds & Bug Tracker

All scenarios executed against the running app (browser, real Chrome session +
API), Rounds 1–3 this audit plus the prior Groq walkthrough (Round 0).

## Scenario results
1. **New user:** Register/login works; lands in farmer chat/dashboard with no intent fork.
   Dashboard crashed on load (BUG-01). Reload silently logged out (BUG-02). Studio
   unusable with empty dropdowns from stale workspace (BUG-03).
2. **AI developer (live Groq):** Provider create/test/discover/add-model/default ✓
   (after BUG-04/05 fixes), KB create ✓, text ingestion ✓ (auto-poll after fix),
   RAG config ✓, retrieval inspection ✓, playground chat ✓ with citations + trace ✓,
   model comparison ✓ (backend-tested; UI used live in Round 0), traces ✓.
3. **Advanced RAG user:** Methods/thresholds/top-K/rewrite configurable; inspector shows
   measured scores. Reranker honestly “skipped” without a rerank model. Chunking options
   real but defaults (1000 chars) make short docs single-chunk (document-level retrieval).
4. **Farmer:** Bengali question → originally env-key dead-end (BUG-08), then English answer
   despite Bengali script (BUG-09); now full Bengali answer with safety notes.
   Weather evidence originally fake zeros in dict-repr (BUG-10/11) → now
   `temp_mean=20.2, humidity=76.0, rainfall_mm=0.26, source=climate_average`.
   Image upload path exists (VisionService chain) — not exercised live this round
   (no sample crop image); uncertainty messaging verified in code + prior round.
   Mobile device pass: **not completed** (desktop browser only) — open item.
5. **Existing user:** Persistence verified (KB/docs/conversations/traces survive reload;
   token now survives reload too after BUG-02 fix). Workspace isolation verified
   (foreign KB/sequence → 404). Delete flows present for KB/doc/model/provider/agent/workflow.
6. **Failure & recovery:** invalid provider key → sanitized 401 message; unsupported
   embedding role (Anthropic) → clear 400; unsupported file → 400; duplicate upload → 409;
   SSRF URLs (127.0.0.1, 169.254.169.254, file://) → blocked; failed ingestion → job error
   visible + retry succeeds after config repair; unauthenticated → 401; empty question
   → frontend disabled send. Timeout behaviour: adapter 60s timeout surfaces as provider
   error + failed trace (compare isolates per-model failures).

## Bug tracker

| ID | Sev | Issue | Root cause | Fix | Regression evidence | Status |
|---|---|---|---|---|---|---|
| BUG-01 | High | Dashboard crash: missing `LoadingSpinner` export | Unused import of renamed export | Removed import (`DashboardPage.jsx`) | Dashboard loads live; lint clean on file | Fixed |
| BUG-02 | High | Reload silently logs out | `AuthProvider` cleared token on any `getMe` failure (incl. aborts) | Clear only on 401/403 (`AuthContext.jsx`) | Reload keeps token (browser-verified) | Fixed |
| BUG-03 | High | Studio all-404, empty provider dropdown | Stale `kb_studio_workspace` from another account; page loaders race layout | Validate in layout; self-healing retry in `studioApi`; clear ws on login/logout | Dropdown populates (12 presets), zero console errors | Fixed |
| BUG-04 | Med | Provider test “UnsupportedProtocol” | Leading-space `base_url` from paste stored verbatim | Strip+validate server-side; strip in adapters/factory | Live Groq test: “11 models discovered” | Fixed |
| BUG-05 | Med | No way to set default model in UI | Table had only Delete | “Make default” button (`ProvidersPage.jsx`) | ★ shown after click | Fixed |
| BUG-06 | Med | AI answers render raw markdown; tokens as raw JSON | Plain-text rendering | `react-markdown` + `formatTokenUsage` (Playground/Traces) | Headings/lists/tables render; “313 prompt · 652 completion · 965 total tokens” | Fixed |
| BUG-07 | Med | Trace deep-link does nothing | `setSelected(idString)` vs object check in render | Fetch trace detail on `?trace=` (`TracesPage.jsx`) | Trace panel opens from Playground link | Fixed |
| BUG-08 | **Critical** | Farmer chat: “LLM provider is not configured… environment” despite Studio Groq connected | Orchestrator used env-only LLM; ignored workspace models | Workspace default chat model first, env fallback (`orchestrator.py`) | Live Bengali farmer answer via Groq; `farmer_chat` trace written | Fixed |
| BUG-09 | High | Bengali question answered in English | UI `x-kb-lang=en` header overrides text detection | Bengali-script detection wins in orchestrator | Full Bengali answer + Bengali safety notes (live) | Fixed |
| BUG-10 | High | Weather tool shows `temp=0.0` as live `nasa_power` | Empty NASA params averaged to 0 and accepted | Treat all-zero params as unavailable → labeled climate fallback (`weather_service.py`) | `source=climate_average` with real normals (live) | Fixed |
| BUG-11 | Low | Tool evidence is Python dict repr in chat UI | `_summarize` used `str(dict)` | `key=value` formatting (`tools.py`) | `temp_mean=20.2, humidity=76.0, …` | Fixed |
| BUG-12 | Med | KB page stale (“0 chunks”) until manual refresh | No polling after async job creation | 3s auto-poll while active (`KnowledgeBaseDetailPage.jsx`) | Doc chunks update without refresh (live) | Fixed |
| BUG-13 | Med | Farmer chats unobservable (no traces) | Traces only written by playground service | `farmer_chat` AITrace on workspace-LLM path | API: 1 farmer_chat trace, Groq tokens reported | Fixed |
| BUG-14 | Med | (Pre-existing) `weather_service` NameError `calendar` | Missing import in fallback path | `import calendar` | `test_agent_fallbacks` green; full suite 144→green | Fixed |
| BUG-15 | High | (Pre-existing) Locked `crewai==0.28.8` cannot import app; `uv lock` unsatisfiable | Pin drift vs code targeting CrewAI ≥1.x; stale index metadata | Pin `crewai>=1.0,<2`, drop unused `crewai-tools`, regenerated `uv.lock` + `requirements-lock.txt` (1.15.50) | `uv lock` succeeds; 144 backend tests pass on 1.x | Fixed |
| BUG-16 | Med | Worker job-claim race (multi-worker double-execute) | SELECT-then-process without claim | Conditional UPDATE claim by rowcount (`jobs/worker.py`) | Live polling ingestion still completes; code-reviewed | Fixed |
| BUG-17 | Med | SQL identifier interpolation in `vector_utils` | f-string table/column from caller | Allowlist single approved target + limit clamp | Community path unchanged; unit-import OK | Fixed |

## Remaining known issues (honest backlog)
- Mobile viewport/device pass not completed (desktop only this audit).

## Round 2 (delta pass, 2026-12-07)

| ID | Sev | Issue | Fix | Status |
|---|---|---|---|---|
| BUG-18 | High | Farmer image upload answered by legacy CrewAI/env path (“LLM provider is not configured”) and duplicated when a question followed | `upload_image` now tries IntelligenceOrchestrator (workspace LLM + tools + safety) first, Crew fallback; response carries sources/confidence | Fixed — live Bengali answer with uncertainty note; vision findings honestly labeled offline/degraded |
| BUG-19 | Med | Studio Playground overflowed horizontally at 390px (631px page width) | `grid-cols-1` + `minmax(0,1fr)` + `min-w-0` + `overflow-wrap:anywhere` | Fixed — re-probed at 386px = viewport width |
| BUG-20 | High | Registration forced every user (incl. AI builders) through farmer-profile steps (district + crops required) | Intent selector at step 1; builder/organization skip farmer steps and land in Studio/dashboard; existing null-intent users get the one-time fork page | Fixed — fork verified live (persisted `farmer` intent, dashboard advisory card shown) |

Round-2 scenario notes:
- **New user:** intent fork intercepts null-intent accounts once; builder registrations skip farmer steps (API + UI verified for existing-user fork; fresh-register builder path covered by backend tests + code path, not a second live browser registration).
- **Farmer mobile:** dashboard/chat/overview have no page-level horizontal overflow at 390px (providers table scrolls inside its container by design).
- **Farmer image:** synthetic leaf image → uncertainty-first Bengali guidance via Groq; vision tier honestly reports offline/degraded in this environment (no env vision keys). Diagnostic accuracy remains unmeasured.
- **Screenshots:** before/after sets under `evidence/screenshots/{before,after}/` (studio overview, farmer chat/dashboard desktop+mobile, playground mobile).
- Farmer image-diagnosis quality unmeasured live (no sample image set); uncertainty messaging exists.
- Studio mobile nav is functional-but-cramped; contrast/keyboard a11y pass incomplete.
- Playground streaming, real reranker providers, LLM-judge eval, pgvector-native ranking: not implemented (see Architecture Audit).
- Legacy `task_worker` mock task types and triple LLM stacks remain (documented tech debt).
