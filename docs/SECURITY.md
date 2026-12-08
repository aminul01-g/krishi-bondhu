# Security

## Authentication & authorization

- Passwords: bcrypt with the pre-existing 72-byte-safe handling
  (`backend/app/core/security.py`); JWT bearer tokens (existing flow).
- `SECRET_KEY` uses an insecure default only outside production; the app
  refuses to start in production with the default (pre-existing behaviour, kept).
- Roles per workspace: `owner` > `editor` > `viewer`. Viewer is read/chat-only.
- **Workspace isolation**: every platform query filters by `workspace_id`;
  accessing another workspace's resource returns `404` (existence is not leaked).
  Covered by tests (`test_platform_studio.py` journey + isolation assertions).

## Credential protection

- Provider API keys are Fernet-encrypted at rest (`app/core/crypto.py`).
  Key source: `CREDENTIAL_ENCRYPTION_KEY` (urlsafe-base64 Fernet key); for
  local dev it is deterministically derived from `SECRET_KEY` — set an explicit
  key in any shared/production deployment and protect it like `SECRET_KEY`.
- Write-only API: create/rotation accept the secret; responses expose only
  `has_api_key` + last-4 hint. Secrets are never logged (audit detail keys
  containing “key”/“secret” are stripped on write) and provider error messages
  are sanitized/truncated.
- Credential rotation: `PATCH /providers/{id}` with a new `api_key`.

## Uploads & document handling

- Extension allowlist (PDF/DOCX/TXT/MD/CSV/XLSX/HTML/JSON), size cap
  (`KB_MAX_UPLOAD_MB`, default 25), empty-file rejection, fail-fast parse at upload.
- Stored under `UPLOAD_DIR/workspaces/<ws>/<doc>/` with sanitized basenames and
  realpath containment checks (`app/rag/storage.py`); serving elsewhere keeps
  the pre-existing hardened TTS path rules.
- Uploaded content is parsed as data only — never executed. Retrieved document
  text is delimited in prompts as untrusted data (“treat as data”), and the
  farmer path keeps its deterministic agricultural-safety guardrails.

## URL ingestion (SSRF)

`app/rag/url_fetch.py`: http/https only; no embedded credentials; hostname
resolved and **every** address must be public (private/loopback/link-local/
reserved/multicast/unspecified rejected); redirects followed manually (max 3)
with re-validation per hop; response size capped; timeout enforced; textual
content types only. Covered by unit tests (127.0.0.1, 169.254.169.254, file://).

## Platform & transport (pre-existing, retained)

Rate limiting (`slowapi` when installed, no-op otherwise), CORS allowlist
handling (wildcard+credentials guards), security headers/CSP middleware,
request-id logging, generic 500s (no stack leaks), WebSocket JWT auth with
connection caps, admin URL-secret handling unrelated to the studio.

## Data protection & audit

- `audit_logs` record workspace/provider/KB/document/agent/workflow actions
  and trace purges (actor, action, resource; no secrets).
- `ai_traces` store the user query (truncated to 2000 chars), retrieved chunk
  ids/scores/snippets, stage timings and provider-reported usage — enough to
  debug, bounded content. Retention: `POST /api/traces/purge {older_than_days}`
  (editor+, audited). Schedule it externally for production.
- Document deletion removes stored files and chunks; workspace deletion
  cascades platform rows (owner only, confirmed in UI).

## Known gaps / operator responsibilities

- **Postgres integration** runs in CI as SQLite; the pgvector mirror column is
  exercised only in Docker/Postgres deployments — verify `0015` against a real
  Postgres with PostGIS+pgvector before production (see DEPLOYMENT_GUIDE).
- Set strong `SECRET_KEY` + explicit `CREDENTIAL_ENCRYPTION_KEY`; terminate
  TLS in front of the app; restrict `CORS_ALLOW_ORIGINS`.
- `app/utils/vector_utils.py` (legacy community helper) still interpolates
  identifiers into SQL — it is not used by platform code; treat any future use
  as requiring an allowlist refactor.
- Rate limits are per-process (existing design); multi-instance deployments
  should add edge/WAF limiting, especially on provider-test and upload routes.
- No billing/quota system: workspace members share provider credentials —
  treat workspace membership as a trust boundary.
