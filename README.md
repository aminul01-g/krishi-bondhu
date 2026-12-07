---
title: KrishiBondhu
emoji: 👀
colorFrom: red
colorTo: blue
sdk: docker
pinned: false
license: mit
short_description: KrishiBondhu – AI-Powered Farmer Assistant built during BUBT
---

# KrishiBondhu (কৃষি বন্ধু)
*Intelligent Farm Companion*

KrishiBondhu is an agricultural assistant for farmers in Bangladesh, built as a hackathon prototype. It combines a CrewAI conversational path (LLM personas — they do not call the service layer through bound tools) with deterministic feature endpoints: a 3-tier vision fallback, Hargreaves-Samani irrigation, Prophet/seasonal market trends, and a Random Forest yield model trained on synthetic data. Advice is localised to Bangladeshi districts and seasons; it is not real-time data and no model here was trained on field-measured data.

**[Live demo on Hugging Face Spaces](https://huggingface.co/spaces/aminul01-hg/KrishiBondhu)**

## System Architecture

KrishiBondhu uses **two complementary backend paths**:

1. **Conversational path** — free-text/voice chat is routed through a CrewAI
   crew led by the *Bengali Interpreter*, which delegates to specialist LLM
   agents (agronomist, market, weather, …) to compose a natural-language reply.
2. **Feature path** — the structured feature endpoints (soil, water, market,
   finance, community, emergency, planner, …) call the **service layer
   directly**. This is where the deterministic domain logic lives: the 3-tier
   vision fallback, the Hargreaves-Samani ET₀ model, Prophet price trends, the
   Random-Forest yield model, credit scoring, etc.

```mermaid
graph TD
    %% Frontend
    subgraph Frontend [React + Vite PWA]
        UI[User Interface]
        Hooks[Custom Hooks & offlineQueue]
        API_SVC[Central API Service]
        i18n[Bengali i18n]
        UI --> Hooks
        UI --> API_SVC
        API_SVC --> i18n
    end

    %% Backend Entry
    subgraph Backend [FastAPI]
        ChatRouter[Chat Endpoints]
        FeatureRouter[Feature Endpoints]
    end

    API_SVC -- HTTP/REST --> ChatRouter
    API_SVC -- HTTP/REST --> FeatureRouter

    %% CrewAI & Agents (conversational path)
    subgraph Agents [CrewAI LLM Agents]
        Interpreter[Bengali Interpreter -- router]
        Agronomist[AgronomistExpert]
        MarketBot[MarketAdvisor]
        WeatherBot[WeatherAdvisor]
        Emergency[EmergencyResponse]
    end

    ChatRouter --> Interpreter
    Interpreter --> Agronomist
    Interpreter --> MarketBot
    Interpreter --> WeatherBot
    Interpreter --> Emergency

    %% Services & Intelligence (feature path — deterministic logic)
    subgraph Services [Service Layer]
        VisionSvc[VisionService - 3 Tier Fallback]
        WeatherSvc[WeatherService - Hargreaves-Samani]
        MarketSvc[MarketService - Prophet Trend]
        YieldSvc[YieldService - Random Forest]
        FinanceSvc[FinanceService - Credit Scoring]
        SusSvc[SustainabilityService]
    end

    FeatureRouter --> Services

    %% Data & Infrastructure
    subgraph Infrastructure [Data & Persistence]
        PG[(PostgreSQL + PostGIS/pgvector)]
        Redis[(Redis - Caching)]
        ML_Models[[Yield Model .pkl]]
    end

    Services --> Infrastructure

    %% External APIs
    subgraph External [External APIs]
        NASA(NASA POWER API)
        HF(HuggingFace ViT)
        Groq(Groq Llama Vision)
    end

    Agents -.uses.-> Groq
    WeatherSvc --> NASA
    VisionSvc --> HF
    VisionSvc --> Groq
```

> **Note:** The CrewAI agents are LLM reasoning personas — they do **not** call
> the service layer through bound tools. Deterministic domain calculations are
> reached via the feature endpoints → service layer. Keeping the two paths
> distinct is intentional; the rationale and roadmap are described in this README.

## Features

- **Crop Disease Detection:** Upload an image of your crop and get a diagnosis via a 3-tier vision fallback chain (HuggingFace ViT → Groq Vision → Rule Engine). When the hosted models are unreachable, the offline tier returns canned text or a hard-coded damage estimate — not a confirmed diagnosis — and no accuracy has been measured for any tier.
- **Smart Irrigation:** Calculates water requirements using the scientific Hargreaves-Samani ET₀ equation and a soil-water balance (root-zone available water capacity from root depth and a loam assumption), fed by NASA POWER weather data. No live satellite wetness feed is wired in.
- **Market Intelligence:** Tracks wholesale prices and forecasts 7-day trends — Prophet fitted on live price history when available, otherwise a calibrated seasonal model. No pre-trained Prophet models ship in the repo; Redis caching for speed.
- **Yield Prediction:** Random Forest trained on 800 synthetic, agronomy-grounded rows (formula-generated, seed 42) — no field-measured training data exists. At inference time NDVI is a weather-derived estimate, flagged `ndvi_estimated`, not satellite data. The committed model file is a Git LFS pointer — run `git lfs pull` or retrain with `backend/scripts/train_yield_model.py`.
- **Offline Mode:** Seamless synchronization for remote areas via IndexedDB queuing.
- **Bilingual Interface:** Built-in Bengali/English support.

## Environment Setup

Copy the example environment file and fill in your keys:

```bash
cp .env.example .env
```

**Required Keys:**
- `GEMINI_API_KEY`: For STT/TTS services.
- `GROQ_API_KEY`: For fallback Llama Vision models.
- `HUGGINGFACE_API_KEY`: For primary disease detection ViT models.
- `WEATHER_API_KEY`: For meteorological data.
- `DATABASE_URL`: Ensure it maps to your Postgres instance (default provided).
- `REDIS_URL`: Ensure it maps to your Redis instance (default provided).

## Running the Application

KrishiBondhu is dockerized for easy deployment. Ensure Docker and Docker Compose are installed.

```bash
docker compose up --build
```

- **Frontend App:** http://localhost:8080
- **Backend API:** http://localhost:8000
- **Swagger Docs:** http://localhost:8000/docs

## Running Tests

The backend includes a pytest suite (unit + integration): 104 tests across 13 files.

```bash
cd backend
python -m pytest --tb=short
```

## Documentation

- [Farmer Guide (Bengali)](./docs/FARMER_GUIDE_BN.md)

## 💧 Irrigation optimizer (innovation mission)

`POST /api/water/advice` now also returns an **optimized_plan**: an exact dynamic
program over the next 7 days that minimises irrigation water while keeping soil
depletion at or below the stress threshold (MAD). It accepts an optional
`rain_forecast` (probability + mm per day), so expected rain reduces pumping instead of
being ignored. The existing advisory and 7-day schedule are unchanged.

- Core: `backend/app/services/irrigation_optimizer.py` (standard library only)
- Tests: `backend/tests/test_irrigation_optimizer.py` (19 pure tests)
- Design, market research and evaluation: [`docs/innovation/`](./docs/innovation/)

The optimizer is a decision aid, not a substitute for local soil testing or extension
advice; its assumptions are documented in the evaluation report.

