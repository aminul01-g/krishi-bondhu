# Deployment Guide

## Docker Compose (recommended)

```bash
cp .env.example .env   # fill secrets! At minimum:
#   SECRET_KEY=<openssl rand -hex 32>
#   CREDENTIAL_ENCRYPTION_KEY=<Fernet key>   (python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
#   DEBUG=false (or omit) for production behaviour
docker compose up --build
```

Services:

| Service | Image/build | Port | Notes |
|---|---|---|---|
| frontend | `frontend/Dockerfile` (nginx SPA) | `8080` | Proxies `/api` to backend |
| backend | `backend/Dockerfile` | `8000` | Runs `alembic upgrade head` then uvicorn (see Dockerfile CMD) |
| postgres | **custom** `docker/postgres/Dockerfile` = PostGIS 15 + pgvector | `5432` | Required by migration `0007`/`0015` (extensions) |
| redis | `redis:7-alpine` | `6379` | Cache/rate-limit support |

> The Postgres service previously used plain `postgres:15`, which cannot
> install PostGIS/pgvector. The custom image installs
> `postgresql-15-pgvector` on top of `postgis/postgis:15-3.4`.
> Existing `postgres_data` volumes from the plain image are PostgreSQL 15
> data directories and are compatible (extensions become available after
> `alembic upgrade head`).

Verify after boot:

```bash
curl http://localhost:8000/docs           # Swagger (platform endpoints under /api)
docker compose exec backend python -c "import app.main"   # import smoke test
# Studio: http://localhost:8080/studio  (register, connect Mock provider, run the journey)
```

## Migrations

- Production (Postgres): `alembic upgrade head` (also in backend container CMD).
  `0015_platform_ecosystem` creates platform tables from model metadata and
  adds the pgvector mirror column + HNSW index; `0017_knowledge_spine` adds KB
  provenance metadata, document review fields and `farmer_feedback`.
- SQLite dev: tables bootstrap via `create_all` when `AUTO_CREATE_TABLES`
  allows (existing behaviour in `app/main.py`); Postgres never uses create_all.
  Existing SQLite files are not altered by `create_all`; delete the dev DB (or
  run the equivalent ALTERs) after pulling the knowledge-spine migration.

## Environment variables (platform-relevant additions)

See `.env.example` for the full list. Key platform vars:

| Var | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | JWT signing (required in prod) | dev default (refused in prod) |
| `CREDENTIAL_ENCRYPTION_KEY` | Fernet key for provider credentials | derived from `SECRET_KEY` (dev only — set explicitly in shared deploys) |
| `KB_RAG_ENABLED` | Farmer chat uses workspace KB retrieval | `false` (legacy corpus) |
| `KB_MAX_UPLOAD_MB` | Document upload size cap | `25` |
| `JOB_LEASE_SECONDS` | Requeue a `running` job after a worker crash | `900` |
| `DATABASE_URL` / `REDIS_URL` | Postgres/Redis (compose overrides) | SQLite fallback locally |
| `LLM_PROVIDER`, `GEMINI_API_KEY`, … | Legacy env LLM for farmer fallback path | — |

Provider API keys for the Studio are **not** env vars — users connect them per
workspace in the UI (encrypted at rest).

## Operational notes

- **Background worker**: the platform DB-poll worker runs inside the backend
  process (started in `app/main.py` startup). Claims are atomic (conditional
  UPDATE) and abandoned jobs are recovered after `JOB_LEASE_SECONDS`. With
  multiple backend replicas, claiming still polls without row locks — run a
  single backend replica or add `SELECT … FOR UPDATE SKIP LOCKED` before scaling.
- **Uploads**: document bytes persist under `UPLOAD_DIR` (compose mounts
  `backend_uploads:/tmp/uploads`). Back this volume up with Postgres.
- **Trace retention**: call `POST /api/traces/purge` on a schedule (e.g. cron)
  with `{older_than_days: 90}` using an editor/owner token.
- **TLS/CORS**: put TLS in front (frontend nginx or a proxy) and set
  `CORS_ALLOW_ORIGINS` to your real origins in production.
- **HF Spaces** deployment (existing) keeps working for the farmer app;
  studio features need the Postgres+persistent-volume setup above for full
  fidelity (SQLite fallback runs, with JSON-vector search).
