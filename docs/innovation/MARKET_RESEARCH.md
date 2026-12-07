# Market Research — KrishiBondhu

Research gathered during this mission on digital agricultural advisory in Bangladesh
and comparable products. Statements about products are limited to what public sources
show.

## Competitive landscape

| Product | What it does | Strength | Limitation |
|---|---|---|---|
| **Plantix** (PEAT) | Photo-based crop diagnosis, weather, community | AI diagnosis from images; Bengali available; large crop list | Diagnosis accuracy varies; needs connectivity and a smartphone; generalised fertiliser advice criticised by farmers |
| **Krishoker Janala** (DAE) | Public pest/disease diagnosis and treatment advice | Government-backed, free | Designed for extension officers, hard for low-literacy farmers to use alone (BRAC BIGD study) |
| **KrishokBondhu** (research, IEEE QPAIN 2026) | Voice-based RAG call centre in Bengali over agricultural handbooks | Bengali voice + RAG; 72.7% high-quality responses in a pilot; composite 4.53 vs 3.13 on KisanQRS | Research pilot; needs a phone call infrastructure; knowledge base must be maintained |
| **Digital agriculture portals (BAMIS, a2i, DAE)** | Weather, prices, advisories | Official data | Fragmented, often form-heavy, not personalised to a plot |
| **Weather apps** | Forecast | Ubiquitous | Not crop-specific; farmers report inaccurate local alerts |

## What farmers and field staff report (evidence)

- Farmers in Bogura, Rangpur and Barishal found many apps cluttered, too technical and
  too generalised; older farmers were overwhelmed at first launch (Observer Bangladesh,
  Dec 2025).
- Trust comes from local relationships: advice from extension officers and neighbours
  is often trusted more than app notifications.
- High data costs and unstable connectivity make photo upload and video unusable in
  many villages.
- Digital price listings often disagree with what traders pay at the haat.
- 4G covers a tiny share of farmland; 2G covers almost all, so voice/SMS fallbacks are
  not a nicety (Digital Agriculture Innovations in Bangladesh, 2024).

## Feature classification

| Idea | Classification | Evidence |
|---|---|---|
| K01 Irrigation Optimizer | **Meaningful improvement.** Irrigation scheduling exists in many apps; an exact DP with MAD constraints and forecast-discounted rain is a differentiated technical approach. | Weather/water services in repo; FAO-56 |
| K02 Market Net-Price Scanner | **Differentiated experience.** Most apps show gross prices. | Farmer complaints about haat prices |
| K05 Voice + IVR/SMS | **Standard need, differentiated execution** if delivered across three channels. | KrishokBondhu research; 2G coverage |
| K04 Disease Early-Warning | **Meaningful improvement** over threshold rules. | Plantix, DAE |
| K03 Crop Lifecycle Calendar | **Standard-ish** (many advisories have calendars) but GDD-driven and weather-aware is better. | Plantix seed-to-seed claim |
| K14 Yield What-If | **Unvalidated hypothesis** given synthetic training data. | Repo limitations |

## Underserved needs

1. **Actionable, plot-specific water decisions** (how much to irrigate), not just a moisture gauge.
2. **Net** market price, including transport and spoilage.
3. Resilient access for feature phones and low bandwidth.
4. Trust and explainability: showing *why* an advisory was produced.

## Differentiation and risks

KrishiBondhu's differentiators are Bengali-first depth, farmer-context grounding and
deterministic domain math. The risk is breadth over depth and simulated data presented
too confidently; every new feature must carry provenance and avoid inventing feeds. The
irrigation optimizer is a good example: it uses only existing computed quantities and an
optional forecast, and states what it assumes.
