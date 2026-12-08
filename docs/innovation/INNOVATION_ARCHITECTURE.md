# Innovation Architecture — KrishiBondhu

Designs for the six selected ideas. **Only K01 is implemented**; the rest are plans.

## K01 · Water-Minimising Irrigation Optimizer (implemented)

### Feature requirements
- FR1: given ETc for a horizon, AWC, initial depletion and MAD fraction, produce an irrigation amount per day.
- FR2: the resulting depletion after every day must be ≤ MAD.
- FR3: among feasible plans, minimise total irrigation water; break ties by lower peak depletion.
- FR4: forecast rain is optional, probability-weighted and discounted by an effective-rain factor.
- FR5: report litres per hectare, water saved versus threshold refill, and a plain-language explanation.
- FR6: invalid inputs raise `ValueError`; the API must not 500 when the optimizer rejects a request.
- FR7: the existing advisory, schedule and DB log are unchanged in behaviour and shape (new fields are additive).

### User stories
- As a farmer, I want to know how much to irrigate each day so I do not waste water or stress my crop.
- As an extension officer, I want to see why a day is flagged so I can explain it.
- As a developer, I want a pure function I can test without a database or an LLM.

### Workflow
1. `/api/water/advice` computes the existing balance (ET₀, Kc, AWC, depletion, MAD).
2. The optimizer receives 7 days of ETc, AWC, current depletion and the optional forecast.
3. A dynamic program explores depletion states (1 mm) with candidate irrigation amounts (none, to half-MAD, to MAD, to field capacity).
4. The optimal path is reconstructed and rendered alongside the existing schedule.
5. The advisory text and `IrrigationLog` write are untouched.

### System architecture
```
water.py endpoint
  ├── WeatherService.calculate_water_balance()   (existing)
  ├── irrigation_optimizer.optimize_irrigation() (new, pure)
  │     └── DP over (day × depletion state)
  ├── KrishiCrew advisory text                    (existing)
  └── IrrigationLog persistence                   (existing)
```
The optimizer has no imports beyond the standard library, so it runs with or without
the heavy ML stack.

### Database changes
None. `IrrigationLog` already stores the moisture index and advice; the optimized plan
is returned in the response. Persisting the plan would need a migration and is deferred.

### API changes (additive)
- `WaterAdviceRequest.rain_forecast: list[RainForecastDay]` (default empty; each day has `probability` and `amount_mm`).
- `WaterAdviceResponse.optimized_plan: dict | None` (null when the optimizer rejects inputs).

### Frontend changes
**Not implemented.** The Water page could render the day-by-day plan and the litres
figure; that is a follow-up UI task.

### AI/ML components
No model. Exact dynamic programming with a lexicographic objective. The "learning" is
the extension of the existing crop coefficient/water-balance model, not a trained
predictor.

### External dependencies
None. Rain is supplied by the caller; the optimizer never fetches or invents a forecast.

### Security requirements
- Inputs are numeric and bounded by validation; no file or code inputs.
- The endpoint already requires an authenticated farmer.
- No new persistence of personal data.

### Testing strategy
19 pure pytest cases: threshold invariant, optimal ≤ naive, rain monotonicity, zero
rain factor, stressed initial soil, determinism, litres conversion, custom MAD,
serialisation shape and invalid inputs.

### Acceptance criteria
- `depletion_after ≤ MAD` for every day in every test scenario.
- Adding rain never increases water use.
- The plan is deterministic and equals the DP optimum on the discretisation.

### Failure scenarios
| Scenario | Behaviour |
|---|---|
| Empty horizon / negative ETc / AWC ≤ 0 | `ValueError` in the library; the endpoint logs a warning and returns `optimized_plan=null` |
| Infeasible state space | `ValueError` ("no feasible schedule") |
| No forecast supplied | Assumes zero rain (same as the existing schedule) |
| AWC not an integer | States are floored, so the plan is conservative, never optimistic |

---

## K02 · Market Net-Price Scanner (designed)
- **Backend:** `market_net_price.py` pure function `rank_markets(price, distance_km, quantity_quintal, spoilage_rate, transport_rate, commission) → list[MarketOption]` with net, break-even distance and a sell/hold hint from the forecast.
- **API:** `POST /api/market/best-markets`.
- **Frontend:** a ranked list with each cost shown and a simulated-data badge when the price source is simulated.
- **Acceptance:** ranking differs from gross ranking on a fixture; every input is displayed.
- **Failure:** missing GPS → fall back to district centroid and say so.

## K03 · Crop Lifecycle Calendar (designed)
- Stage from GDD; operations derived from a crop-calendar table; persisted per plot; offline-cached. **Acceptance:** a fixture season yields the reference stage on the reference date.

## K04 · Disease Early-Warning (designed)
- `leaf_wetness_hours(rh, tmin, tmax, rain) → float` proxy and `disease_pressure(crop, temp, wetness_hours) → {level, drivers}`. **Risk:** daily data under-approximates wetness; parameters must be cited per disease.

## K05 · Voice + IVR/SMS (designed)
- Channel adapter interface (`send_sms`, `place_call`), consent, length limits for Bengali, mock provider for tests. **Blocked** on a real provider; no credentials exist here.

## K14 · Yield What-If Simulator (designed, experiment)
- Sliders over the existing yield features; deterministic sensitivity (one-at-a-time deltas) and a range from model residuals. It must display the synthetic-training limitation next to every number. **Acceptance:** monotonic response to input improvements and an always-visible disclaimer.
