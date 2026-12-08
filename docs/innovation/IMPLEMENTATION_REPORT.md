# Implementation Report — KrishiBondhu

## Implemented innovation

**K01 · Water-Minimising Irrigation Optimizer** — an exact dynamic program that plans a
7-day irrigation schedule, wired into the existing water advisory.

## Files changed

| File | Change |
|---|---|
| `backend/app/services/irrigation_optimizer.py` | **New.** `RainDay`, `OptimizerInput`, `IrrigationDay`, `IrrigationPlan`, `optimize_irrigation()`. Standard library only. |
| `backend/app/api/endpoints/water.py` | Added optional `rain_forecast` to the request, `optimized_plan` to the response, and an optimizer call that fails soft. Existing advisory, schedule and DB logging untouched. |
| `backend/tests/test_irrigation_optimizer.py` | **New.** 19 pure tests. |
| `docs/innovation/*` | Mission documentation. |

## Algorithm

Soil depletion evolves as `D[t+1] = clamp(D[t] + ETc[t] − rain[t] − irrigation[t], 0, AWC)`
with the hard constraint `D[t+1] ≤ MAD`. Depletion is discretised at 1 mm and states are
floored (never rounded up), so the plan can under-estimate moisture but never
over-estimate it. For each state the candidate irrigation amounts are: none, enough to
reach half-MAD, enough to reach MAD, and enough to reach field capacity. Costs are
compared lexicographically: `(total water, peak depletion)`. With 7 days and ≤ ~200
states the search is trivial.

Forecast rain is `probability × amount × 0.8` (effective-rain factor), documented and
adjustable; with no forecast the expected rain is zero, matching the existing schedule.

## What is demonstrably real

- `depletion_after ≤ MAD` holds in every day of every test scenario.
- Optimized water is never more than the naive threshold-refill baseline.
- More forecast rain never increases water use; a zero rain factor makes a forecast
  irrelevant.
- Already-stressed soil is watered on day 0.
- Invalid inputs raise `ValueError`.
- 19 tests pass; `water.py` byte-compiles.

## Not implemented

- **Frontend rendering** of the optimized plan on the Water page.
- **Persistence** of the plan (no migration).
- **A real rainfall forecast feed**: the caller may supply one; the app does not fetch it.
- K02, K03, K04, K05 and K14 are designs in `INNOVATION_ARCHITECTURE.md` only.

## Verification limitation

The KrishiBondhu environment has no installed venv with its heavy ML stack, so the full
FastAPI app was not executed in this environment. The pure optimizer was tested with an
available pytest environment and `--noconftest`; `water.py` was syntax-checked with
`py_compile`. The endpoint's runtime behaviour (imports, request model) was not exercised.
