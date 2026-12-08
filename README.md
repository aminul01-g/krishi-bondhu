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

KrishiBondhu is an agricultural assistant for farmers in Bangladesh, built as a hackathon prototype. It combines a CrewAI conversational path (LLM personas with service tools bound — see "Agent tools" below) with deterministic feature endpoints: a 3-tier vision fallback, Hargreaves-Samani irrigation, Prophet/seasonal market trends, and a Random Forest yield model trained on synthetic data. Advice is localised to Bangladeshi districts and seasons; it is not real-time data and no model here was trained on field-measured data.

**[Live demo on Hugging Face Spaces](https://huggingface.co/spaces/aminul01-hg/KrishiBondhu)**

## Product direction (independent reassessment)

Krishi Bondhu is a **farmer-first agricultural intelligence platform with a
knowledge spine**:

- **Farmer surface** (Bengali-first): five loops only — **Ask** (chat / voice /
  photo, cited), **Today** (weather, irrigation, pest alerts, seasonal tasks),
  **My Farm** (field hub, plots, diary), **Market**, and **Help** (emergency,
  DAE offices, expert escalation).
- **Krishi Studio** (for agronomists, organisations and developers):
  agricultural **knowledge operations** — knowledge bases tagged by crop,
  region, season, authority and trust level; document review workflow;
  retrieval evaluation; traces; and a **farmer feedback queue** that closes
  the loop from a thumbs-down in the field to a corpus fix.
- Deferred until the core is excellent: farmer community, marketplace,
  traceability, sustainability and credit-scoring pages. Their backend
  endpoints remain but are no longer part of the farmer navigation.

The design system is "Field Almanac": warm paper, field green, turmeric accent,
self-hosted Noto Sans Bengali + Inter, 24px stroke icons (no emoji as UI icons),
44px+ touch targets and visible keyboard focus.

### The knowledge spine

```mermaid
graph LR
    subgraph Farmer [Farmer surface - Bengali]
        Ask[Ask<br/>voice / text / photo]
        Answer[Answer + citations<br/>+ confidence + trust]
        Rate[Thumbs up / down<br/>+ reason + comment]
    end
    subgraph Intelligence [Intelligence layer]
        Orch[IntelligenceOrchestrator]
        Tools[Domain tools<br/>weather / water / market / yield]
        Ret[Hybrid retrieval<br/>BM25 + dense + RRF]
    end
    subgraph Knowledge [Krishi Studio - knowledge operations]
        KB[Knowledge bases<br/>crop / region / season /<br/>authority / trust level]
        Docs[Documents<br/>draft -> in_review -><br/>published / rejected]
        Review[Review queue<br/>farmer feedback]
        Eval[Retrieval evaluation]
    end
    Ask --> Orch
    Orch --> Ret
    Orch --> Tools
    Ret --> KB
    KB --> Docs
    Orch --> Answer
    Answer --> Rate
    Rate --> Review
    Review --> Docs
    Docs --> Eval
    Eval --> KB
```

## System Architecture

KrishiBondhu uses **two complementary backend paths**:

1. **Conversational path** — free-text/voice chat is routed through a CrewAI
   crew led by the *Bengali Interpreter*, which delegates to specialist LLM
   agents (agronomist, market, weather, …) to compose a natural-language reply.
   The streaming chat endpoint (`POST /chat/stream`) instead uses the
   tool-augmented `IntelligenceOrchestrator` (see "Agent tools" below); the
   CrewAI crew is still used by the community, planner, recommendations, and
   water endpoints.
2. **Feature path** — the structured feature endpoints (soil, water, market,
   finance, community, emergency, planner, …) call the **service layer
   directly**. This is where the deterministic domain logic lives: the 3-tier
   vision fallback, the Hargreaves-Samani ET₀ model, Prophet price trends, the
   Random-Forest yield model, credit scoring, etc.

### Agent tools

Eight of the sixteen CrewAI agents have real service tools bound
(`backend/app/agents/tools.py`), so an agent can now go
agent → tool → service instead of reasoning from the LLM alone:

| Agent | Tool | Service function |
|---|---|---|
| `market_advisor` | `get_market_prices` | `MarketService.get_current_prices` |
| `weather_advisor` | `get_weather` | `WeatherService.get_weather_data` |
| `water_advisor` | `calculate_water_balance` | `WeatherService.calculate_water_balance` |
| `yield_planner` | `predict_yield` | `yield_service.predict_yield` |
| `disease_analyst` | `analyze_crop_image` | `VisionService.analyze_image` |
| `soil_scientist` | `analyze_soil_npk` | `SoilService.analyze_npk` |
| `agronomist_expert` | `predict_growth_stage` | `AgronomyService.predict_growth_stage` |
| `finance_advisor` | `get_eligible_subsidies` | `FinanceService.get_eligible_subsidies` |

The streaming chat path has its own separate tool registry
(`backend/app/intelligence/tools.py`: `weather`, `water_balance`, `market`,
`yield`, `diary`) used by the `IntelligenceOrchestrator`. The two tool sets
wrap the same services; they are not the same code path.

Limits, stated plainly:

- The other eight agents (`bengali_interpreter`, `farm_manager`,
  `alert_advisor`, `community_connector`, `procurement_advisor`,
  `emergency_response`, `traceability_manager`, `sustainability_coach`)
  still have no tools bound — there is no clean service function for their
  roles yet, and none was invented for them.
- `predict_yield` needs a database session for the diary-history lookup.
  The tool refuses to run without one (it returns a `no_db_session` error)
  instead of inventing history; bind one with
  `YieldPredictionTool.bind_db(session)`.
- Tools return the service result as JSON, including the service's own
  `simulated` / `source` flags. A simulated market price or a
  weather-derived NDVI estimate is still flagged as such — binding tools
  does not make the underlying data real.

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

> **Note:** Eight of the sixteen CrewAI agents now have service tools bound
> (see "Agent tools" above); the other eight are still LLM reasoning
> personas with no tools. Deterministic domain calculations are also
> reached via the feature endpoints → service layer, and the streaming
> chat path uses the `IntelligenceOrchestrator` with its own tool registry.
> The rationale and roadmap are described in this README.

## Features

- **Crop Disease Detection:** Upload an image of your crop and get a diagnosis via a 3-tier vision fallback chain (HuggingFace ViT → Groq Vision → Rule Engine). When the hosted models are unreachable, the offline tier returns canned text or a hard-coded damage estimate — not a confirmed diagnosis — and no accuracy has been measured for any tier.
- **Smart Irrigation:** Calculates water requirements using the scientific Hargreaves-Samani ET₀ equation and a soil-water balance (root-zone available water capacity from root depth and a loam assumption), fed by NASA POWER weather data. No live satellite wetness feed is wired in.
- **Market Intelligence:** Tracks wholesale prices and forecasts 7-day trends — Prophet fitted on live price history when available, otherwise a calibrated seasonal model. No pre-trained Prophet models ship in the repo; Redis caching for speed.
- **Yield Prediction:** Random Forest trained on 800 synthetic, agronomy-grounded rows (formula-generated, seed 42) — no field-measured training data exists. At inference time NDVI is a weather-derived estimate, flagged `ndvi_estimated`, not satellite data. The committed model file is a Git LFS pointer — run `git lfs pull` or retrain with `backend/scripts/train_yield_model.py`.
- **Offline Mode:** Seamless synchronization for remote areas via IndexedDB queuing.
- **Bilingual Interface:** Built-in Bengali/English support.
- **Knowledge spine:** knowledge bases carry crop/region/season/authority/trust
  metadata; documents have a review workflow (`draft → in_review → published →
  rejected`, rejected documents are excluded from farmer retrieval); citations
  shown to farmers carry the owning knowledge base's trust level and authority.
- **Farmer feedback loop:** thumbs-up/down on an answer with a reason and
  optional comment, stored with the exact question, answer and cited chunks;
  studio curators triage the queue in **Studio → Farmer Feedback**.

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

The backend includes a pytest suite (unit + integration): 127 tests across 14 files, including the agent-tool wiring tests in `tests/test_agent_tools.py` (verified by running the suite: 127 passed).

```bash
cd backend
python -m pytest --tb=short
```

## AI Studio — Multi-Provider AI, RAG & Agricultural Intelligence Platform

KrishiBondhu now also ships a **configurable AI engineering platform** at `/studio`
(share the backend/accounts with the farmer experience, separate interface):

- **Workspaces** with roles (owner/editor/viewer) — every resource is workspace-isolated.
- **Provider & Model Studio** — connect your own providers (OpenAI, OpenRouter, Groq,
  Ollama, vLLM/custom OpenAI-compatible, Google Gemini, Anthropic, Hugging Face — plus a
  deterministic Mock and local sentence-transformers). API keys are Fernet-encrypted at
  rest, never returned by the API, rotatable; models have roles (chat/embedding/rerank/
  vision/audio), capabilities, defaults and optional user-supplied pricing.
- **Knowledge Base Studio** — multiple KBs with configurable chunking
  (fixed/recursive/paragraph/sentence), uploads (PDF/DOCX/TXT/MD/CSV/XLSX/HTML/JSON),
  SSRF-guarded URL ingestion, duplicate detection, versioning/re-indexing, and a real
  asynchronous ingestion pipeline (parse → chunk → embed → index) with job tracking/retries.
- **RAG Studio + Playground** — dense/BM25/hybrid retrieval, metadata filters, thresholds,
  query rewriting, optional reranking, persisted conversations, model comparison, and a
  retrieval inspector showing measured scores and citations. Token usage/cost are shown only
  when genuinely known (provider-reported / user-supplied pricing).
- **Evaluation** — datasets with expected documents/chunks and exact retrieval metrics
  (hit rate, Recall@K, Precision@K, MRR) plus clearly-labeled deterministic proxies.
- **Agent Studio + Workflows** — agricultural assistant configurations bound to models/KBs/
  real tools (templates included), and a validated sequential workflow executor
  (ingest → retrieve → generate) backed by the same services.
- **Observability** — per-run AI traces (stage timings, retrieved chunks, errors) with
  search/filter/purge, usage analytics and an audit log.

The Bengali-first farmer experience is unchanged; enable `KB_RAG_ENABLED=true` to have
farmer chat retrieve from workspace knowledge bases (+ the seeded system KB) through the
same RAG service.

**Try it without any API keys:** sign in → **AI Studio** → Providers → add type **Mock**
→ add models `mock-chat` / `mock-embed` → create a Knowledge Base → upload a document →
wait for the job to finish → ask a question in the Playground and inspect the trace.

Honest verification status: provider adapters are contract-tested offline
(`httpx.MockTransport`) and the full journey is tested end-to-end with the deterministic
Mock adapter; live-provider verification needs your own credentials (see
[`docs/AI_PROVIDER_INTEGRATION.md`](./docs/AI_PROVIDER_INTEGRATION.md)).

Documentation: [Product Vision V2](./docs/PRODUCT_VISION_V2.md) ·
[Target Architecture V2](./docs/TARGET_ARCHITECTURE_V2.md) ·
[Design System V2](./docs/DESIGN_SYSTEM_V2.md) ·
[Agricultural Intelligence V2](./docs/AGRICULTURAL_INTELLIGENCE_V2.md) ·
[Final Reassessment Report](./docs/FINAL_REASSESSMENT_REPORT.md) ·
[Project Audit](./docs/PROJECT_AUDIT.md) ·
[System Architecture](./docs/SYSTEM_ARCHITECTURE.md) ·
[Database Design](./docs/DATABASE_DESIGN.md) ·
[API Documentation](./docs/API_DOCUMENTATION.md) ·
[RAG Architecture](./docs/RAG_ARCHITECTURE.md) ·
[Provider Integration](./docs/AI_PROVIDER_INTEGRATION.md) ·
[Security](./docs/SECURITY.md) ·
[Development Guide](./docs/DEVELOPMENT_GUIDE.md) ·
[Deployment Guide](./docs/DEPLOYMENT_GUIDE.md) ·
[Roadmap](./docs/IMPLEMENTATION_ROADMAP.md)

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

## 🧪 Evidence, knowledge intelligence & evaluation (innovation mission six)

The farmer assistant now scores the **evidence behind every answer** before
generating: weak retrieval caps the displayed confidence and instructs an
honest "insufficient evidence" reply (with DAE/expert guidance) instead of
fluent invention — see the `Evidence: strong/none` badge and
`evidence_quality` in chat payloads (`backend/app/intelligence/evidence.py`).
Farmer retrieval also prefers knowledge bases whose crop/region/season tags
match the farmer's context (graceful widening when nothing matches).

Crop photos pass a **quality gate** first (dark/blurry/tiny/unreadable →
retake advice, no diagnosis) before any vision tier runs
(`backend/app/services/image_quality.py`).

In **Studio → Knowledge Intelligence**, curators can scan a knowledge base
for cross-document numeric contradictions (e.g. divergent fertilizer rates,
shown with both snippets as review candidates — never auto-resolved) and
crop/topic coverage gaps. **Evaluation** gains NDCG@K, a seeded realistic
Bengali/English Bangladesh-agriculture dataset (20 items), and a reproducible
offline ablation (`backend/scripts/run_retrieval_ablation.py`): on the
starter corpus, keyword (NDCG@4 0.701) ≥ hybrid (0.680) > BM25 (0.652), and
Bengali-only questions hit just 1/6 lexically against the English corpus —
the measured case for the multilingual dense leg (see
[`docs/EXPERIMENTS.md`](./docs/EXPERIMENTS.md)).

Mission-six documentation: [Project assessment](./docs/PROJECT_ASSESSMENT.md) ·
[Feature inventory](./docs/EXISTING_FEATURE_INVENTORY.md) ·
[Idea catalog (30 scored)](./docs/IDEA_CATALOG.md) ·
[Selection report](./docs/IDEA_SELECTION_REPORT.md) ·
[Experiments](./docs/EXPERIMENTS.md) ·
[User simulation & UX testing](./docs/USER_SIMULATION_AND_UX_TESTING.md) ·
[Bugs & fixes](./docs/BUGS_AND_FIXES.md) ·
[Implementation report](./docs/IMPLEMENTATION_REPORT.md) ·
[Progress log](./docs/INNOVATION_PROGRESS.md)

Honest limits remain: live-provider quality needs your own keys (Mock-verified
here), vision accuracy on Bangladeshi field photos is unmeasured, and the
yield model is still synthetic-trained — each is labeled in-product and
tracked in [`docs/TECHNICAL_DEBT.md`](./docs/TECHNICAL_DEBT.md).

