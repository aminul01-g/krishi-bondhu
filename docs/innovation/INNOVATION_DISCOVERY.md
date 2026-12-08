# Innovation Discovery — KrishiBondhu

Source-level baseline for the innovation mission. The full idea list is in
`IDEA_CATALOG.md`.

## What the repository actually is

A broad bilingual (Bengali/English) agricultural PWA for Bangladeshi farmers:
FastAPI + async SQLAlchemy (PostgreSQL/PostGIS/pgvector in production, SQLite
fallback), React 18 + Vite + Tailwind frontend, 16 CrewAI personas in 5 crews, an
intelligence layer (farmer-context assembler, RAG over a bilingual corpus, keyword
intent routing, a tool registry for weather/water/market/yield/diary, grounded LLM
synthesis with citations and provenance), and 19 API router modules.

Target users: smallholder farmers (Bengali-first, mobile-first, low literacy),
plus dealers, buyers, consumers verifying traceability, insurers, extension experts
and community answerers.

## Current capabilities (verified in code)

- Weather and water: NASA POWER daily data with Bangladesh climate normals,
  Hargreaves–Samani ET₀ with FAO-56 extraterrestrial radiation, crop coefficients,
  root-zone AWC, MAD, 7-day schedule, persisted irrigation logs.
- Market: current prices, nearby mandis with haversine distance, 7-day forecast,
  trend, optional DAM adapter, honesty-labelled simulated provider.
- Agronomy: GDD phenology and probabilistic disease/drought/pest risk.
- Soil, vision (HF ViT → Groq vision → honest offline fallback), yield, finance,
  sustainability (IPCC Tier-1), traceability (hash chain + HMAC QR), community,
  marketplace, emergency, memory, tasks, authenticated WebSocket.
- Safety: a deterministic agricultural-safety guardrail layer.
- Frontend: 19 pages, PWA, IndexedDB emergency queue, bilingual locales.

## Limitations and unfinished functionality

- Market data simulated by default; NDVI is a weather proxy flagged as estimated;
  the yield model is trained on synthetic data.
- Vision accuracy is unmeasured; the offline tier returns generic text.
- PostGIS/vector features degrade to empty lists on SQLite.
- SMS provider is unwired; the background worker only mocks tasks.
- Full backend suite cannot run without the heavy ML dependency stack; no venv is
  provisioned in this environment.
- Several front/back integrations are unused, and docs still drift from code.

## Strengths to build on

- Bengali-first design (UI, numerals, TTS/STT, corpus, intent keywords).
- Deterministic domain math rather than LLM arithmetic.
- Provenance conventions (`ToolTrace`, `PredictionProvenance`, `IntelligenceResult`).
- Graceful degradation everywhere.
- Safety guardrails for chemicals.
- Real persistence, migrations and a broad service layer.

## Where innovation plugs in

- Services: `backend/app/services/` (deterministic domain logic consumed by routers).
- Routers: `backend/app/api/endpoints/` registered in `main.py`.
- Intelligence: `intelligence/tools.py`, `intent.py`, `knowledge_corpus.py`.
- Frontend: `frontend/src/pages/`, `services/api.js`, locales.
