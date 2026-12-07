# Idea Selection Report — KrishiBondhu

## Scoring method

`score = 0.20·UV + 0.20·MD + 0.15·TF + 0.15·AID + 0.15·PU + 0.10·LTP + 0.05·COS`

UV user value · MD market differentiation · TF technical feasibility ·
AID AI/ML engineering depth · PU practical usefulness · LTP long-term potential ·
COS cost and operational sustainability. Scores were assigned before the
implementation decision and are not adjusted to fit it.

## Scores

| # | Idea | UV | MD | TF | AID | PU | LTP | COS | Weighted |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| K01 | Irrigation Optimizer | 9 | 8 | 9 | 8 | 9 | 8 | 9 | **8.55** |
| K02 | Market Net-Price Scanner | 9 | 7 | 9 | 5 | 9 | 7 | 9 | **7.80** |
| K05 | Bengali Voice + IVR/SMS | 9 | 8 | 6 | 6 | 9 | 8 | 6 | **7.65** |
| K04 | Disease Early-Warning | 8 | 7 | 7 | 7 | 8 | 8 | 7 | **7.45** |
| K03 | Crop Lifecycle Calendar | 8 | 6 | 8 | 5 | 8 | 7 | 8 | **7.05** |
| K15 | Bengali Grounded Chat Citations | 8 | 6 | 7 | 6 | 8 | 7 | 7 | **7.00** |
| K10 | Spray Window Advisor | 8 | 6 | 9 | 4 | 8 | 6 | 9 | **7.00** |
| K06 | Offline Advisory Pack | 8 | 6 | 8 | 4 | 8 | 7 | 8 | **6.90** |
| K14 | Yield What-If Simulator | 7 | 6 | 7 | 7 | 7 | 7 | 7 | **6.80** |
| K12 | Multi-Plot NDVI Timeline | 7 | 6 | 6 | 6 | 7 | 8 | 6 | **6.55** |
| K07 | Farm Profitability Ledger | 7 | 6 | 8 | 4 | 7 | 6 | 8 | **6.45** |
| K09 | Input Purchase Planner | 7 | 5 | 8 | 4 | 8 | 6 | 8 | **6.40** |
| K08 | Expert Escalation Router | 7 | 6 | 7 | 4 | 7 | 7 | 7 | **6.35** |
| K13 | Price Alert Subscriptions | 7 | 5 | 8 | 3 | 7 | 6 | 8 | **6.10** |
| K11 | Insurance Risk Explainer | 6 | 5 | 7 | 5 | 6 | 6 | 7 | **5.85** |

## Selected portfolio

### High priority
1. **K01 Irrigation Optimizer** (8.55) — highest score; converts existing water-balance math into an actionable, optimal plan with no new data dependency.
2. **K02 Market Net-Price Scanner** (7.80) — second highest; directly addresses a verified farmer complaint (gross prices vs haat reality) and reuses the market service.
3. **K05 Voice + IVR/SMS** (7.65) — highest user value for the least-connected farmers; the only selection blocked on an external provider, which is why it is designed rather than implemented.

### Medium priority
4. **K04 Disease Early-Warning** (7.45) — improves an existing capability with agronomic grounding.
5. **K03 Crop Lifecycle Calendar** (7.05) — turns stage detection into a working calendar.

### Ambitious experimental
6. **K14 Yield What-If Simulator** (6.80) — highest AI/ML depth among the non-selected ideas, but explicitly experimental because the underlying yield model is trained on synthetic data. Chosen over K12 (NDVI timeline), which is blocked on a satellite key and is more integration than research.

## Rejected and why

- K15/K10 (7.00) are excellent small utilities but do not justify a mission slot over the selected set.
- K06 (6.90) is valuable but infrastructure rather than product intelligence.
- K12 (6.55) requires an external satellite key absent in this environment.
- K07/K09/K08/K13/K11 are sound follow-ups below the cut.

## Implementation decision

**K01 was implemented** in this mission: `backend/app/services/irrigation_optimizer.py`
(exact DP), wired into `POST /api/water/advice` with an optional rain forecast, and 19
pure tests. The other five are designs only and are not claimed as implemented.
