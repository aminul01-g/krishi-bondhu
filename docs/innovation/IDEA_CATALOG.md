# Idea Catalog — KrishiBondhu

Fifteen differentiated ideas grounded in the actual product: a bilingual FastAPI +
React PWA with real NASA POWER weather, FAO-56 ET₀, soil-water balance, a CrewAI layer,
RAG over a bilingual corpus, PostGIS, vision tiers, market/finance/sustainability
services and a farmer-context assembler.

---

### K01 · Water-Minimising Irrigation Optimizer
**Problem.** The advisory says whether soil is below the stress threshold, but not how much to irrigate or when, and it ignores forecast rain.
**Users.** Smallholder farmers, especially rice and wheat growers, and extension officers advising them.
**Solution.** An exact dynamic program over a 7-day horizon: soil depletion evolves with ETc, forecast rain (probability-discounted) and irrigation; a plan is feasible only if depletion never exceeds MAD. Among feasible plans it minimises total water, then peak depletion. Returns a per-day plan, litres per hectare, water saved versus threshold refill, and a plain-language explanation.
**Difference.** An optimal, explainable schedule rather than a day-by-day "looks dry" heuristic, and it uses rain instead of pretending rain does not exist.
**Value.** Less pumping cost, less water stress, and a defensible "why" for each day.
**Feasibility.** High (implemented). **Tech.** Python stdlib DP, wired into `/api/water/advice`. **Data.** Existing ETc/AWC/depletion plus an optional forecast. **Complexity.** M. **Cost.** Negligible CPU.
**Risks.** 1 mm discretisation; forecast uncertainty is discounted, not modelled probabilistically; assumes a single soil layer.
**Success measures.** Never exceeds MAD on synthetic traces; water ≤ naive refill; more rain never increases water use; all invariants tested.
**Status.** Implemented in this mission.

---

### K02 · Market Net-Price Scanner
**Problem.** A mandi quoting a higher price can pay less after transport and spoilage; the farmer sees gross price only.
**Users.** Farmers deciding where to sell; buyer/dealer intermediaries.
**Solution.** For a crop, quantity and GPS, rank nearby markets by net revenue = price × quantity × (1 − spoilage) − transport cost − commission, with a break-even distance and a sell/hold hint when a forecast is available.
**Difference.** Decision-grade net price with every cost shown, not a raw price feed.
**Value.** Higher realised income from the same harvest.
**Feasibility.** High. **Tech.** Existing market service + haversine + a pure netting function. **Data.** Market prices (real DAM when configured, otherwise clearly labelled simulated). **Complexity.** S. **Cost.** None.
**Risks.** Simulated prices must never be presented as real; spoilage and transport coefficients are estimates.
**Success measures.** Net ranking differs from gross ranking on a fixture; every input to the calculation is displayed.
**Status.** Not implemented; designed.

---

### K03 · Crop Lifecycle Calendar
**Problem.** Growth stage is a day bucket; farmers lack a dated list of what to do this week.
**Users.** Farmers planning a season; extension workers.
**Solution.** GDD-driven stages per crop → dated operations (sowing, fertiliser splits, weeding, irrigation checks, harvest window) fused with weather and pest risk; persisted per plot; exportable to the offline PWA.
**Difference.** A plan tied to heat accumulation and local weather, not a static table.
**Value.** Timely operations instead of reacting after damage.
**Feasibility.** High. **Tech.** Existing agronomy service + planner. **Data.** Crop calendars, GDD. **Complexity.** M. **Cost.** Low.
**Risks.** Cultivar and region variation; calendar must be editable and labelled as a guide.
**Success measures.** Stage transitions match a reference GDD table; tasks appear on the correct dates for a fixture season.
**Status.** Not implemented; designed.

---

### K04 · Disease Early-Warning from Canopy Wetness
**Problem.** Disease risk currently uses simple humidity/temperature thresholds.
**Users.** Farmers, especially during the monsoon.
**Solution.** Estimate leaf-wetness hours from daily RH, temperature and rainfall, then score diseases using cardinal temperatures and wetness-duration requirements; return a pressure level, the driving factors and a preventive window.
**Difference.** Duration-based, agronomically grounded pressure instead of a single threshold, with drivers shown.
**Value.** Earlier preventive action, less unnecessary spraying.
**Feasibility.** Medium-high. **Tech.** Weather service + a pure disease model. **Data.** Daily weather; hourly would be better and is not available. **Complexity.** M. **Cost.** None.
**Risks.** Daily data under-approximates wetness hours; disease parameters must be sourced per crop.
**Success measures.** Higher pressure for humid/rainy fixtures than dry ones; deterministic and explained.
**Status.** Not implemented; designed.

---

### K05 · Bengali Voice + IVR/SMS Fallback
**Problem.** Low literacy and low connectivity exclude many farmers; the app assumes a smartphone and data.
**Users.** Farmers with feature phones or intermittent internet.
**Solution.** Voice-first advisory (existing STT/TTS), plus an SMS/IVR fallback that delivers the day's advisory and receives simple numeric replies.
**Difference.** The same advisory through three channels with graceful degradation.
**Value.** Genuinely inclusive access.
**Feasibility.** Medium (needs an SMS/IVR provider). **Tech.** Existing audio/TTS, `sms_provider.py` (currently unwired). **Data.** Farmer phone, advisory text. **Complexity.** L. **Cost.** Per-message provider fees.
**Risks.** SMS length and Bengali encoding; consent and cost control; no provider is configured in this environment.
**Success measures.** Advisory delivered end-to-end through a mock provider; Bengali text length within SMS limits.
**Status.** Not implemented; designed. Blocked on an SMS/IVR provider.

---

### K06 · Offline Advisory Pack
**Problem.** Offline support exists only for emergency reports.
**Users.** Farmers in low-connectivity areas.
**Solution.** Pre-cache the day's advisories, calendar and market snapshot in IndexedDB; queue farmer actions and replay idempotently.
**Difference.** Offline-first reading and queuing, not just an emergency form.
**Value.** The product keeps working without bars.
**Feasibility.** High. **Tech.** Existing `idb` queue pattern, Workbox. **Data.** Advisory payloads. **Complexity.** M. **Cost.** None.
**Risks.** Stale advice offline must be timestamped; sync conflicts.
**Success measures.** App serves the last advisory with a stale badge while offline; queued actions replay exactly once.
**Status.** Not implemented; designed.

---

### K07 · Farm Profitability Ledger
**Problem.** The diary records entries, but plot-level profit is not visible.
**Users.** Farmers and finance advisors.
**Solution.** Per-plot revenue/cost ledger with category breakdown, season P&L and a break-even yield.
**Difference.** Plot-level, season-aware economics rather than a global report.
**Value.** Better crop choices and input budgeting.
**Feasibility.** High. **Tech.** Existing diary/finance services. **Data.** Farmer entries. **Complexity.** M. **Cost.** None.
**Risks.** Garbage in, garbage out; entries are self-reported.
**Success measures.** Fixture ledger totals reconcile; break-even matches hand calculation.
**Status.** Not implemented; designed.

---

### K08 · Expert Escalation Router
**Problem.** Community answers are unreviewed; expert matching is only a PostGIS lookup.
**Users.** Farmers needing authoritative answers; extension officers.
**Solution.** Route questions to relevant experts by crop/topic/district, attach farmer context, suggest similar solved answers, track resolution and reputation.
**Difference.** A knowledge network with accountability instead of an open feed.
**Value.** Faster, more reliable answers.
**Feasibility.** Medium-high. **Tech.** PostGIS, RAG retrieval, notifications. **Data.** Expert profiles, Q&A history. **Complexity.** M-L. **Cost.** Low.
**Risks.** Expert availability; reputation gaming.
**Success measures.** A fixture question routes to the correct expert; similar-answer retrieval is relevant.
**Status.** Not implemented; designed.

---

### K09 · Input Purchase Planner
**Problem.** Farmers guess fertiliser/pesticide quantities and spend more than necessary.
**Users.** Farmers, dealers.
**Solution.** From crop, area, soil test and stage, compute product quantities, cost and a safe-use checklist; link to dealer inventory.
**Difference.** Quantities tied to the farmer's own soil and plot, with safety built in.
**Value.** Lower input cost, correct doses.
**Feasibility.** High. **Tech.** Existing soil service + marketplace. **Data.** Soil test, crop area. **Complexity.** M. **Cost.** None.
**Risks.** Recommendations must defer to the product label and the DAE; never exceed label doses.
**Success measures.** Fixture calculations match agronomic references; safety notice always present.
**Status.** Not implemented; designed.

---

### K10 · Weather-Aware Spray Window
**Problem.** Spraying before rain or in wind wastes money and pollutes.
**Users.** Farmers applying pesticide.
**Solution.** From the forecast, find the next 3-hour windows with low rain probability and acceptable wind, with a countdown and a safety notice.
**Difference.** A tiny, deterministic, high-value utility rather than another chatbot.
**Value.** Better efficacy, less waste, safer application.
**Feasibility.** High. **Tech.** Existing weather service. **Data.** Forecast (when available) or explicit "no forecast". **Complexity.** S. **Cost.** None.
**Risks.** Without a real forecast feed the feature must say so rather than invent windows.
**Success measures.** Windows respect rain/wind thresholds on a fixture; no window is shown when forecast data is absent.
**Status.** Not implemented; designed.

---

### K11 · Insurance Risk Explainer
**Problem.** The quote shows a premium but not why, or what a payout would be.
**Users.** Farmers considering crop insurance.
**Solution.** Show the risk class inputs, the weather-index basis, a payout simulator across weather scenarios and an honest "what this policy does not cover".
**Difference.** Explainable underwriting instead of a flat percentage.
**Value.** Informed participation and trust.
**Feasibility.** Medium-high. **Tech.** Existing finance service. **Data.** Historical weather, sum insured. **Complexity.** M. **Cost.** None.
**Risks.** Must not imply guaranteed payout; basis risk is real and must be stated.
**Success measures.** Premium components sum to the quote; simulator matches the formula.
**Status.** Not implemented; designed.

---

### K12 · Multi-Plot Field Hub with NDVI Timeline
**Problem.** PostGIS exists but the field experience is a single map; NDVI is a weather proxy.
**Users.** Farmers with several plots; extension officers.
**Solution.** Plot polygons, per-plot crop/stage, NDVI history from a real provider when a key exists (clearly "estimated" otherwise), and zone risk aggregation.
**Difference.** Plot-level spatial intelligence with explicit data provenance.
**Value.** See which plot needs attention, not just "the farm".
**Feasibility.** Medium (needs Sentinel Hub/GEE credentials for real NDVI). **Tech.** PostGIS, frontend map, provider adapter. **Data.** Satellite key. **Complexity.** L. **Cost.** Provider-dependent.
**Risks.** Must never present an estimate as satellite NDVI.
**Success measures.** With mocks, a timeline renders and each point is labelled real/estimated.
**Status.** Not implemented; designed. Blocked on a satellite data key.

---

### K13 · Price Alert Subscriptions
**Problem.** Farmers miss favourable price moments.
**Users.** Farmers with market-focused crops.
**Solution.** Subscribe to crop/market thresholds; deliver via in-app notification, SMS or the existing WebSocket; deduplicate alerts.
**Difference.** Push instead of pull.
**Value.** Better sell timing.
**Feasibility.** High (in-app part). **Tech.** Scheduler + notification service. **Data.** Price feed. **Complexity.** M. **Cost.** SMS fees.
**Risks.** Simulated prices must be labelled in alerts; alert fatigue.
**Success measures.** A fixture price crossing triggers exactly one alert.
**Status.** Not implemented; designed.

---

### K14 · Yield What-If Simulator
**Problem.** The yield number is a point estimate with a model the farmer cannot interrogate.
**Users.** Farmers planning inputs; extension officers.
**Solution.** Sliders for inputs, irrigation and sowing window; show a yield range with the model's assumptions and the sensitivity of each factor; clearly separate model output from measured history.
**Difference.** Interactive, uncertainty-aware planning instead of a single number.
**Value.** Better input decisions.
**Feasibility.** Medium. **Tech.** Existing yield service + a deterministic sensitivity layer. **Data.** Real farm history is scarce. **Complexity.** M. **Cost.** None.
**Risks.** The underlying model is trained on synthetic data; presenting ranges from it can imply more validity than exists.
**Success measures.** Monotonic responses to better inputs; the disclaimer is always shown.
**Status.** Not implemented; designed (ambitious, validity-limited).

---

### K15 · Bengali Grounded Chat with Citations
**Problem.** The chat layer cites but the UI does not surface sources and tool traces prominently.
**Users.** All chat users.
**Solution.** Render citation chips and a "tools used" panel for every answer, with a Bengali/English toggle and the ability to open the source document snippet.
**Difference.** Visible grounding in the farmer's language.
**Value.** Trust and verifiability.
**Feasibility.** High. **Tech.** Existing SSE events + React components. **Data.** Existing traces. **Complexity.** S-M. **Cost.** None.
**Risks.** Citation UI can imply more verification than the RAG layer provides.
**Success measures.** Every streamed answer shows its citations; toggling language preserves them.
**Status.** Not implemented; designed.
