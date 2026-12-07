# Development Guide

## Local setup (no Docker)

Backend (Python ≥3.11, [uv](https://docs.astral.sh/uv/) recommended):

> **Known pin defect (pre-existing):** the locked `crewai==0.28.8` cannot
> import this codebase (`app/config/agent_llm.py` targets CrewAI ≥1.x —
> `crewai.llms.base_llm`). If startup fails with
> `ModuleNotFoundError: No module named 'crewai.llms'`, upgrade the CrewAI
> pin in your environment (`uv pip install "crewai>=1.0,<2"` or the pip
> equivalent) — that is the version the agent code was written against.
> A deliberate pin bump + lockfile regeneration is tracked in
> `IMPLEMENTATION_ROADMAP.md`.

```bash
cd backend
uv sync            # or: pip install -r requirements.txt
cp ../.env.example .env   # set DEBUG=true + a dev SECRET_KEY locally
uv run alembic upgrade head        # Postgres; SQLite dev bootstraps via create_all
uv run uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxies /api to :8000)
```

Open http://localhost:5173 → register → you land in the farmer app; open
**AI Studio** (top bar) or `/studio` for the platform. To explore without any
API keys: Studio → Providers → add type **Mock**, add its `mock-chat` /
`mock-embed` models, create a knowledge base, upload a text/PDF document,
then use the Playground.

Optional flags:

- `KB_RAG_ENABLED=true` — farmer chat retrieval prefers workspace KBs (+ system KB) over the legacy corpus layer.
- `KB_MAX_UPLOAD_MB=25` — document upload cap.
- `CREDENTIAL_ENCRYPTION_KEY=<fernet key>` — explicit credential encryption key
  (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).

## Tests & checks

```bash
# Backend (SQLite in-memory; no network/keys needed)
cd backend && uv run pytest --tb=short
uv run pytest tests/test_platform_studio.py tests/test_provider_adapters.py -q

# Frontend
cd frontend && npm test && npm run lint && npm run build
```

Provider adapter tests use `httpx.MockTransport`; studio journey tests use the
deterministic Mock adapter. Neither verifies live providers (by design — see
`AI_PROVIDER_INTEGRATION.md`).

## Code map (new platform code)

| Path | What |
|---|---|
| `backend/app/providers/` | Adapter protocol, presets/factory, OpenAI-compat/Gemini/Anthropic/HF/Mock/Local |
| `backend/app/rag/` | Chunking, parsing, ingestion pipeline, retrieval, metrics, SSRF-safe URL fetch, storage, model resolver |
| `backend/app/jobs/worker.py` | DB-poll worker (ingest/reembed/evaluate/workflow) |
| `backend/app/services/playground_service.py` | Chat execution (retrieval→tools→LLM→trace), compare support |
| `backend/app/services/evaluation_service.py`, `workflow_service.py` | Eval runs; workflow executor |
| `backend/app/api/endpoints/{workspaces,providers,knowledge,rag,agents,traces,evaluations,workflows}.py` | Studio REST API |
| `backend/app/core/{crypto,platform_deps}.py` | Credential encryption; workspace tenancy helpers |
| `backend/app/models/platform_models.py` | All platform tables (+ migration `0015`) |
| `frontend/src/pages/studio/*`, `components/layout/StudioLayout.jsx`, `services/studioApi.js` | Studio UI (`/studio/*`) |

## Conventions for changes

- New platform tables: add to `platform_models.py` + a new Alembic migration
  (keep `0015` immutable once deployed); register imports in `db_models.py`/models `__init__`.
- New provider: protocol + preset + MockTransport tests (see AI_PROVIDER_INTEGRATION.md).
- New workflow node type: handler in `workflow_service.py` + add to
  `SUPPORTED_NODE_TYPES` + a journey test. No handler, no node.
- Every platform query must filter by `workspace_id`; add an isolation assertion to tests.
- Never return/log secrets; keep “unknown” values (`null` tokens/cost) honest.
