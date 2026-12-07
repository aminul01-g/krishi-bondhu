# Evaluation Report — KrishiBondhu

## What was measured

| Check | Command | Result |
|---|---|---|
| Optimizer unit tests | `pytest --noconftest tests/test_irrigation_optimizer.py` | **19 passed** |
| Endpoint syntax | `py_compile app/api/endpoints/water.py` | OK |
| Full backend suite | not runnable here (no provisioned venv; heavy ML stack) | **Not verified** |

## Behavioural evidence

- **Constraint satisfaction:** across all scenarios, every day's depletion stays at or
  below the MAD threshold.
- **Optimality vs baseline:** total water is ≤ the existing threshold-refill approach.
- **Rain sensitivity:** with the same ETc, more expected rain never increases water use,
  and heavy rain eliminates irrigation entirely.
- **Uncertainty handling:** a 25%-probability rain uses at least as much water as a
  certain one; a zero effective-rain factor reproduces the no-forecast plan.
- **Recovery:** soil already above MAD is irrigated on the first day.
- **Determinism:** two identical runs produce identical plans.
- **Units:** litres per hectare equals total mm × 10,000.
- **Validation:** empty horizons, negative ETc, zero AWC, bad MAD fractions, bad rain
  factors and negative initial depletion all raise `ValueError`.

## What was NOT measured

- **Field validation.** No plot was irrigated with this plan; there is no yield or water
  measurement from real use. Agronomic benefit is argued from the water-balance model,
  not demonstrated.
- **Forecast accuracy.** Rain is caller-supplied; the effect of forecast error on the
  plan was not studied.
- **Full-stack execution.** The FastAPI route could not be started without the project
  dependencies, so only compilation is verified.
- **Frontend.** The plan is not displayed anywhere yet.
- **Comparison to naive scheduling on real data.** The baseline used is the code's own
  threshold-refill logic on synthetic traces.

## Honest assessment

The optimizer is a correct, tested algorithm with a clear constraint model. It assumes
a single soil layer, a constant daily ETc for the horizon, and a conservative effective
rain factor. Those assumptions should be validated against field data before the plan
is presented to farmers as superior to their current practice. The 1 mm discretisation
can under-water by at most about 1 mm per state transition, which is conservative.
