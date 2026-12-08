# User Simulation & UX Testing (Mission Six, Phase Eleven)

**How:** Real browser (Chromium via browse automation) against the running app — backend uvicorn (SQLite, `KB_RAG_ENABLED=true`) + Vite dev frontend (:5173, `/api` proxy). Docker daemon was unavailable in this environment, so the Docker path is **unverified here** (documented, not claimed). account(s) created fresh for the simulation; Mock provider used (no live keys exist in this env — generation quality therefore unverified, UI/backend behavior verified).

Screenshots (in `docs/screenshots/`; purple `eNN` tags are the automation overlay, not product UI): `knowledge-intelligence.png`, `evaluations-seeded.png`, `chat-evidence-none-bn.png`, `chat-evidence-en.png`, `chat-photo-quality.png`.

## Persona journeys performed

### P1/P5 — Builder/developer (Studio first-run)
1. Open `/` → redirected through dashboard attempt to `/onboarding` (unauthenticated guard works).
2. Register: selected "I build with AI", name/phone/password → **landed on Studio Overview** with live counts (0s) and get-started checklist. 
3. **Defect found immediately:** first load fired concurrent `/api/workspaces` + `/api/analytics/overview` → both **500** (workspace-creation race + logging crash). → B-02 fixed, retested with a fresh account: exactly 1 workspace, 0 console errors.
4. Providers: added **Mock provider**, test-connection → `ok` (verified via API: `last_test_status=ok`). Added `mock-chat` (chat, default) and `mock-embed` (embedding, dim 64, default) models — visible in Models table.
5. Knowledge Bases: created "Rice Advisory (Sim)" with embedding model, crops=`rice`, region=`Rangpur`, season=`Rabi`, authority + trust=`expert` — provenance line renders on detail page.
6. Added two text documents with **contradictory urea rates (50 vs 120 kg)** → both ingestion jobs `completed · 100%`, 1 chunk each, status `ready`.
7. **Knowledge Intelligence page:** scanned → "1 contradiction candidate · 4 missing topic cells", card shows `rice · fertilizer · mass_kg`, spread 2.4×, both claims with document titles + snippets, coverage present/missing lists. ✅ (Slice D end-to-end)
8. **Evaluation:** clicked "Seed Bengali/English … dataset" → dataset appeared (20 items); opened it → 20 questions listed including Bengali-script item. ✅ (Slice E)
9. Playground page loads without console errors. ✅

### P2 — Farmer (Bengali-first chat)
10. `/app/chat` loads in Bengali UI with suggested questions, voice/photo controls, TTS-enable alert (dismissible).
11. Asked (Bengali): "রাবি মৌসুমে ধানের জন্য ইউরিয়া কত কেজি দেব?" → streamed Bengali answer with safety notes, citation chips (Aman calendar, fertilizer, Boro water, soil health), weather tool trace — and badge **"Evidence: none — insufficient evidence · confidence 45%"**. Correct honesty: lexical retrieval cannot bridge Bengali question → English corpus (measured ablation: Bengali hit 1/6). The answer's urea specifics came from the Mock generator echoing tools/context — with a real LLM this path is where abstention wording takes effect.
12. Asked same in English → badge **"Evidence: strong · confidence 75%"** with citations. Contrast proves the badge tracks retrieval, not the question topic.
13. Uploaded a **too-dark photo** (generated canvas → real file upload): answer leads with Bengali uncertainty disclaimer ("AI-assisted estimate, not a confirmed diagnosis"), vision findings state the quality problem, UI banner: "Photo quality looks poor (too_dark, blurry). Please retake a sharper, brighter photo in daylight." ✅ (Slice B)
14. Reloaded chat → conversation history persisted. ✅

### P3/P4/P6 — Student/researcher/expert/RAG-dev perspectives
Covered by the same surfaces: KB detail shows chunk counts/trust/provenance (researcher), Knowledge Intelligence exposes both sides of a contradiction with snippets (expert), Providers/Models/Traces expose roles, defaults, test status (ML/RAG dev). Deep playground trace inspection was exercised at API level by the automated suite (`test_platform_studio.py` journey) rather than repeated manually here.

## Defects found & fixed during simulation

| ID | Defect | Fix | Retest |
|---|---|---|---|
| B-02a | Concurrent first-load `/api/workspaces` **500** (SQLite race in default-workspace creation; duplicate "My Workspace" rows) | Per-user asyncio lock + IntegrityError recovery in `ensure_default_workspace` | Fresh-account registration live: 1 workspace, 0 errors; regression tests in `test_logging_and_workspace_race.py` |
| B-02b | Error logging itself crashed (`Logger._log() got unexpected keyword 'exc'`) masking 500s when structlog absent | `_StdlibCompatLogger` in `core/logging.py` | Unit tests + live log shows clean 200s/errors |
| B-01 | (Intentional behavior change) vision fallback tests used fake JPEG bytes, now correctly rejected by quality gate | Tests updated to real photos | Suite green (210 at mission end) |

Full detail: `BUGS_AND_FIXES.md`.

## Second live run — local Chromium (Playwright) on a fresh database (2026-12-08 follow-up)

The paired explore-browser went offline, so the full journey was repeated against a **fresh DB with system Chromium driven directly** (Playwright), which also re-verified the B-02 fix from zero. Screenshots: `local-dashboard.png`, `local-kb-detail.png`, `local-knowledge-intelligence.png`, `local-playground.png`, `local-evaluation-run.png`, `local-chat-mobile.png`.

- **Farmer:** landing (Bengali) → CTA → register ("Local Tester Two") → onboarding step 2 (division/district) → login → dashboard (rice advice, weather, honestly "সিমুলেটেড দাম"/simulated market prices) → chat bn (**Evidence: none**) vs en (**Evidence: strong**) reproduced → dark photo refused with retake banner → sharp photo accepted with **no** new quality warning → market page (labeled "অনুমানিত"/estimated + heuristic fallback) → diary empty-state → history persisted. **Zero console/network errors.**
- **Studio:** exactly **1 workspace** for the fresh account (B-02 fix holds from zero) → Mock provider (`ok`) → chat+embedding models → KB (Rangpur/Rabi/rice tags) → **real `.txt` file upload** ingested → text doc → Knowledge Intelligence contradiction (50 vs 120 kg) → Playground conversation answered → Retrieval Explorer loads → Evaluation seed (20 items) + **run executed end-to-end** (worker completed in ~1.7 s; metrics recorded incl. `mean_ndcg_at_k: 0.0` — expected, since sim-KB doc ids ≠ starter-corpus ids) → farmer thumbs-down submitted and **found in Studio → Farmer Feedback** → Traces loads → mobile-viewport (390×844) chat renders.
- **Defects found & fixed during this run:** B-05 (`nav.dashboard` literal header — locale key added + parity test; retested live) and B-06 (eval runs list never refreshed — active-run polling added; retested live, auto-flips to completed). One transient: a resumed-session `401` cleared the token once between harness launches (same profile relaunched); direct login immediately after worked (`/api/auth/me` 200) and did not recur across subsequent launches — assessed as a test-harness profile-relauch artifact, not reproduced as a product defect.
- **Frontend tests after fixes:** 33 passed (22 prior + 11 i18n parity). Backend unchanged this run (210 passed).

## Not exercised live (honest gaps)

- **Real LLM generation quality** (Mock only) — needs provider keys (D1).
- **Voice STT/TTS quality** — UI present; no STT provider configured.
- **Docker deployment** — daemon unavailable in this environment for a local compose run; however, the GitHub CI **build job passed** on PR #22 (see B-07), so the Docker image build itself is CI-verified.
- **Eval *run* execution in UI** — seeding verified; runs are covered by automated integration tests with MockModels; a UI run against the sim KB with corpus-id expectations would score ~0 by construction (expected ids are starter-corpus ids), so it was not presented as a meaningful demo.
- Native mobile devices — responsive layout spot-checked via desktop viewport only; CSS uses existing mobile-first patterns from prior missions.
