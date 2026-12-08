# Security & Reliability Audit

Scope: studio platform + farmer paths touched by it. Backend enforcement was tested
via API (not just UI restrictions).

## What is genuinely good
- **Credential handling:** Fernet-encrypted provider keys, write-only API (hint-only
  responses), rotation endpoint, audit trail without secrets, sanitized provider errors
  (key never in messages/logs; verified live — a pasted key with surrounding whitespace
  initially broke calls, now stripped server-side).
- **Workspace isolation:** every platform query filters by `workspace_id`; foreign
  resources return 404 (not 403). Verified live (second user's token → 404 on KB/traces).
- **Upload safety:** extension allowlist, size cap (`KB_MAX_UPLOAD_MB`), sha256 duplicate
  detection, fail-fast parse, sanitized storage paths with containment checks.
- **SSRF:** URL ingestion resolves DNS per hop, blocks private/loopback/link-local/
  reserved ranges, manual redirects, size/timeout/content-type caps. Unit-tested
  (127.0.0.1, 169.254.169.254, file://).
- **Prompt-injection posture:** retrieved content is delimited as data in prompts;
  documents are parsed, never executed; farmer chemical advice passes a deterministic
  safety guard regardless of model output.
- **AuthN:** bcrypt (72-byte-safe), JWT, production refuses default `SECRET_KEY`,
  rate limiting on auth routes.

## Findings & fixes applied this audit
| # | Finding | Severity | Fix |
|---|---|---|---|
| S1 | Session token wiped by transient `getMe` failures (availability) | Med | Clear only on 401/403 |
| S2 | Stale persisted workspace id → permanent studio 404s after account switch | Med | Validate + self-heal retry; clear on login/logout |
| S3 | `base_url`/API-key whitespace from paste → silent provider failures | Med | Strip + scheme-validate server-side; strip in adapters |
| S4 | Studio sensitive endpoints had no per-route rate limits (only global default when slowapi installed) | Med | `@limiter.limit` on provider test (10/min), uploads (20/min), URL ingest (10/min), chat (20/min), compare (10/min) — no-op safe without slowapi |
| S5 | `vector_utils` interpolated SQL identifiers | Med | Allowlist the single approved (table, column); clamp limit |
| S6 | Worker SELECT-then-process race → double execution under multiple workers | Med | Conditional-UPDATE claim by rowcount |
| S7 | NASA empty-data presented as live zeros (integrity) | High | All-zero params → unavailable → labeled climate fallback |
| S8 | Farmer chat had no trace (observability blind spot) | Low | `farmer_chat` traces on workspace-LLM path |

## Remaining risks (documented, not hidden)
- **Encryption-key derivation:** without `CREDENTIAL_ENCRYPTION_KEY`, the Fernet key is
  derived from `SECRET_KEY`. Acceptable for self-hosted dev; shared/prod deployments
  must set an explicit key and treat it like `SECRET_KEY`. Rotation of the *encryption*
  key itself (re-encrypting stored credentials) is not implemented.
- **No refresh tokens / password reset / email verification** — 24h access tokens only.
- **Rate limiting is per-process** and optional (slowapi). Multi-instance deploys need
  edge limiting; the new per-route limits help but don’t solve distribution.
- **Worker lease:** a worker dying mid-job leaves the job `running` until manual retry
  (status-based retry only accepts `failed`). Add lease expiry/requeue — tracked.
- **Postgres-only paths** (pgvector mirror/ANN index) untested in CI (SQLite only);
  Docker daemon unavailable in audit env. Backend enforcement tests run on SQLite.
- **Dependency risk:** the CrewAI pin drift (BUG-15) showed lockfiles can rot silently;
  recommend CI job that imports `app.main` from a clean install.
- **File-serving:** document bytes are read via DB-stored paths with containment checks;
  the legacy TTS endpoint remains basename+pattern restricted (pre-existing, verified in
  code review). No antivirus/content scanning on uploads (accepted risk for self-hosted).
- **Secrets in traces:** queries truncated to 2000 chars; retrieved snippets stored —
  acceptable for a self-hosted workbench, but retention purge should be scheduled.

## Reliability notes
- Job retries with attempts/backoff-state, idempotency keys, per-stage progress: solid.
- JSON-column mutation bug class (in-place dict/list assignment not detected by
  SQLAlchemy) bit workflow/evaluation results during development — fixed by copy
  assignment; watch for regressions wherever JSON fields are mutated in place.
- Error handling in studio routers is consistent (404-hiding, sanitized provider errors);
  the farmer `main.py` handlers remain bespoke (known debt).
