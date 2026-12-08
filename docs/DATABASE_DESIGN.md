# Database Design

Dialects: **PostgreSQL** (production, PostGIS + pgvector) and **SQLite**
(local dev/tests via `create_all`). Platform tables are additive — migration
`0015_platform_ecosystem` (down_revision `0014_add_missing_tables`) creates
them from model metadata and adds the Postgres `embedding_vector` mirror column.

## Platform entities (`backend/app/models/platform_models.py`)

| Table | Purpose | Key fields / notes |
|---|---|---|
| `workspaces` | Tenant boundary | `id` (uuid str), `owner_id` FK users (nullable for the system workspace), `settings` JSON |
| `workspace_members` | RBAC | unique (workspace, user); role `owner`/`editor`/`viewer` |
| `provider_connections` | User-connected providers | `provider_type` preset, `base_url` override, `encrypted_api_key` (Fernet ciphertext only), `api_key_hint` (last-4), enable/default flags, last-test status |
| `model_configurations` | Chat/embedding/rerank/vision/audio models | `model_id` exact identifier, `role`, `capabilities` JSON, `embedding_dim`, optional user-supplied pricing (`*_price_per_1m`, null = unknown), default-per-role flag |
| `knowledge_bases` | Independent corpora | `embedding_model_config_id` + snapshot `embedding_model_id`/`embedding_dim`, `chunking_config` JSON (`strategy`, `chunk_size`, `overlap`), tags, archive flag, `is_system` |
| `documents` | Ingestion unit | `source_type` upload/url/seed, sha256 `checksum` (duplicate detection per KB), `status` pending/processing/ready/failed, `current_version` |
| `document_versions` | Version history | unique (document, version), storage path, checksum/size/mime |
| `ingestion_jobs` | Background queue | `job_type` ingest/reembed/evaluate/workflow, `status`, `stage`, `progress`, `attempts`/`max_attempts`, `idempotency_key` unique, `payload`/`result` JSON |
| `document_chunks` | Searchable units | `embedding_json` canonical vector, `embedding_dim`, `embedding_model`, `search_text` (lowercased for BM25), chunk metadata; Postgres-only `embedding_vector vector(3072)` mirror added by migration (zero-padded, HNSW cosine index) |
| `rag_configurations` | Saved pipelines | KB ids JSON, chat/embedding/reranker model ids, method, top-K, threshold, system prompt, generation params, query-rewriting flag |
| `playground_conversations` / `playground_messages` | Studio chat | Multi-turn messages with `sources` citations, `trace_id`, model snapshot, token usage (nullable), latency |
| `ai_traces` | Observability | operation, provider/model, stage timings JSON, retrieved chunk ids+scores JSON, token usage (null unless reported), status/error |
| `audit_logs` | Security audit | actor, action, resource, detail JSON (secrets filtered out on write) |
| `agents` | Configured assistants | system prompt, model/KB bindings, `tool_names` allowlist JSON, language, generation params |
| `evaluation_datasets` / `evaluation_items` / `evaluation_runs` | Eval harness | items carry question/reference/expected doc+chunk ids; runs snapshot full config + metrics + per-item results |
| `workflows` / `workflow_executions` | Automation | `graph` JSON `{nodes, edges}` (validated), execution node results |

Legacy farmer tables (`users`, `conversations`, diary, market, community, …)
are unchanged. The legacy `conversations` table is deliberately not reused
for the playground (one-shot transcript+reply shape).

## Invariants enforced in code

- Every platform row carries `workspace_id`; routers filter by it and return
  404 for foreign resources.
- A KB's embedding dimension is fixed by its first successful embedding;
  mismatched models fail ingestion with an explicit message (re-embed in a
  new KB or with a consistent model).
- Duplicate document content (same sha256) in a KB is rejected with 409.
- Re-ingesting a document version replaces its chunks in one transaction.
- Exactly one default model per (workspace, role) and one default provider
  connection per workspace (enforced on write).

## SQLite ↔ Postgres parity

| Concern | SQLite | Postgres |
|---|---|---|
| Embeddings | JSON list in `embedding_json` | Same + pgvector mirror |
| BM25 | Computed in Python over chunk search text | Same computation (identical scores for same data) |
| Migrations | `create_all` bootstrap | Alembic `0015` (+ mirror column/index) |
| Jobs | DB-poll worker | Same worker |

## Migration safety

`0015` is additive (no column drops/renames on existing tables), `checkfirst`
creates, and downgrade drops only platform tables. Backfill: none required —
default workspaces are created lazily per user on first studio use
(`ensure_default_workspace`), so existing farmer data needs no migration.
