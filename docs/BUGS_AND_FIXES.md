# Bugs & Fixes Log

## B-02 — First-load 500s: default-workspace race + logging crash (found by browser simulation)

- **Scenario:** Fresh registration → "I build with AI" → Studio first load.
- **Expected:** Overview loads; exactly one default workspace.
- **Actual:** Console/backend showed `GET /api/workspaces 500` and `GET /api/analytics/overview 500` on first load (200 on retry); workspace switcher listed **two** "My Workspace (owner)" rows for the new account.
- **Root causes (two):**
  1. `ensure_default_workspace` (`backend/app/core/platform_deps.py`) relied on `SELECT … FOR UPDATE`, which is a **no-op on SQLite**. Concurrent first-load requests (StudioLayout + Overview effects; React dev double-effects) both passed the "no workspace" check and created separate workspace rows; when both took the owned-workspace recovery path they also collided on the `workspace_members` unique constraint → `IntegrityError` → 500.
  2. Error logging crashed while handling the 500: `get_logger` returned a bare stdlib logger (structlog absent in this venv), and call sites pass structlog kwargs (`logger.exception(..., exc=str(exc))` at `main.py:119`) → `TypeError: Logger._log() got an unexpected keyword argument 'exc'`, masking the original error.
- **Fixes:**
  - Per-user `asyncio.Lock` around default-workspace creation (single-process/SQLite path; Postgres keeps the row lock), plus `IntegrityError` catch → rollback → re-lookup by captured `user_id` (lookup by raw id because rollback expires ORM instances — a second-order bug caught by the regression test).
  - `_StdlibCompatLogger` (`backend/app/core/logging.py`): accepts structlog-style kwargs, folds them into the message, maps `exc`/`exc_info` correctly.
- **Regression tests:** `backend/tests/test_logging_and_workspace_race.py` — compat-logger kwargs (3 tests), sequential idempotency, faithful lost-race simulation (loser's lookup misses → commit collides → recovery returns winner), concurrent first-create gather (3 sessions → 1 workspace).
- **Retest:** Fresh-account registration in the real browser after restart: exactly **1** workspace in switcher, **0** console errors, backend log **0** occurrences of `500` across the entire remaining journey (providers, KB, ingestion, chat, photo, eval seed all 200/201).
- **Residual:** Pre-fix duplicate workspaces in an existing DB are not auto-merged (data migration would be a product decision); new accounts are unaffected.

## B-01 — Vision fallback tests used invalid image bytes (behavior change, not a gate bug)

- **Found by:** full-suite run after Slice B (2 failures in `test_agent_fallbacks.py`).
- **Cause:** Tests wrote `b"\xff\xd8\xff\xe0" + b"\x00"*100` as a "JPEG". Pre-gate code never opened the file (tiers skipped without keys → offline text). The new quality gate correctly classifies unreadable bytes and refuses analysis — the intended product behavior.
- **Fix:** Tests now generate a real, usable 400×400 photo via Pillow so they still exercise the tier-fallback intent. Gate unchanged.
- **Verified:** `test_agent_fallbacks.py` 10 passed; full backend suite green (210 passed at mission end).

## B-03 — Ablation script metric wiring returned all-zero (caught before recording)

- **Found by:** first run of `scripts/run_retrieval_ablation.py` — every method scored hit=0.000.
- **Cause:** Doc-level retrieved ids were passed in the chunk-id slot while expectations went to the doc-id slot of `retrieval_metrics_for_item`, so nothing ever matched.
- **Fix:** Expectations passed in the chunk slot for doc-level retrieval (documented in script). Rerun produced the recorded measurements in `EXPERIMENTS.md`. No results were published from the buggy run; the output file was overwritten by the corrected run in the same session (no external artifact had consumed it).

## B-04 — Recovery lookup crashed on expired ORM instance (caught by regression test)

- **Found by:** `test_ensure_default_workspace_recovers_from_lost_race` first run.
- **Cause:** After `rollback()`, accessing `user.id` triggered a lazy refresh in async context.
- **Fix:** `_find_workspace(db, user_id)` takes the raw id captured before any rollback. (Covered under B-02 fix; listed separately because it was a distinct failure mode.)

## B-05 — Dashboard header showed literal i18n key `nav.dashboard` (found in second local run)

- **Scenario:** Fresh local Chromium run (Playwright, fresh DB) → farmer dashboard.
- **Actual:** Header rendered the raw key `nav.dashboard` instead of a translated title (visible in screenshot `local-dashboard.png`).
- **Root cause:** `Navigation.jsx` TopBar maps `dashboard → 'nav.dashboard'`, but the `nav` block in both `en.json` and `bn.json` lacked a `dashboard` entry (all sibling keys present).
- **Fix:** Added `nav.dashboard` to both locales ("Dashboard" / "ড্যাশবোর্ড"); added a parity guard test (`frontend/src/locales/i18n-parity.test.js`, 11 tests) asserting every TopBar titleMap key resolves in en and bn without echoing the raw key.
- **Retest:** Same live session after HMR: header shows "ড্যাশবোর্ড", literal key absent; vitest parity file green (frontend total 22 → 33).

## B-06 — Evaluation runs list never refreshed after starting a run (found in second local run)

- **Scenario:** Studio → Evaluation → seed dataset → Start run.
- **Actual:** Backend run completed in ~1.7 s (verified in DB: status `completed`, job `completed`, metrics incl. `mean_ndcg_at_k` recorded), but the UI kept showing the run as active indefinitely — the page only reloaded data once, immediately after the POST, and never polled. Users had to manually reload/refresh to learn the outcome.
- **Root cause:** `EvaluationsPage` had no polling for async run completion while ingestion/eval jobs execute in the background worker.
- **Fix:** Poll `reload()` every 3 s only while at least one run is `pending|running|queued` (`EvaluationsPage.jsx`).
- **Retest:** Live: started a second run; list auto-flipped to a second `completed` badge within one poll cycle (≤3 s) with no manual reload; NDCG metric label visible. Screenshot `local-evaluation-run.png`.

## B-07 — PR #22 dependency conflicts with `main` (crewai pin + pydantic arg schemas)

- **Scenario:** Opening PR `mission/innovation-six → main` (#22) conflicted in `backend/requirements.txt` and `backend/requirements-lock.txt`: this branch pins `crewai>=1.0,<2` (code targets the 1.x API), `main` pins `crewai==0.28.8` with a CI-proven pin set (P1 tool-bound agents + py3.11 CI fixes landed on `main` independently).
- **Resolution (evidence-based, not coin-flip):** merged `main` locally. Its `config/agent_llm.py` is forward-compatible (tries `crewai.llms.base_llm`, falls back for 0.28.8) and this branch never touched the agent files, so P1's tool-bound agents auto-merged cleanly. Kept CrewAI 1.x: `requirements.txt` takes main's pins with `crewai>=1.0,<2`, `agents/tools.py` imports `BaseTool` from `crewai.tools` on 1.x (crewai_tools fallback kept), and `requirements-lock.txt` stays this branch's (it matches the merged `pyproject.toml`, which main never changed; a regenerated lock churned 652 lines of untested bumps).
- **CI failure 1 (resolver):** main's pins (`aiofiles==25.1`, `pydantic-settings==2.14`, `openai==1.109.1`, `python-dotenv==1.0.0`, langchain 0.1.x block) cannot resolve with any CrewAI 1.x. Aligned to venv-proven versions (`aiofiles==24.1.0`, `pydantic-settings==2.16.4`, `openai==2.54.0`, `python-dotenv==1.2.4`, langchain-core 1.9.2 block, `google-generativeai==0.8.6`, `protobuf==5.29.6`); verified with `uv pip compile requirements.txt`.
- **CI failure 2 (collection):** `MarketPriceArgs has no attribute 'model_fields'` — main's `tools.py` defined tool-arg models with `pydantic.v1` (correct for crewai-tools 0.1.6 on 0.28.8); CrewAI 1.x expects v2 models. Tied the arg-model import to the same branch as the BaseTool import (v2 on 1.x, v1 on legacy).
- **Retest:** local imports + 233 backend tests pass; GitHub CI on PR #22 fully green — frontend, lint, security-scan, test (3m22s, py3.11), and the Docker **build** job (7m59s). This also upgrades the earlier "Docker unverified" note: the Docker build path is now CI-verified (runtime compose smoke still not run).

## Known unfixed issues carried forward

See `TECHNICAL_DEBT.md` D1–D18 (live-provider verification, vision field validation, synthetic yield model, `main.py` monolith, DualPath, etc.). None were hidden; none were introduced by mission six except as documented trade-offs.
