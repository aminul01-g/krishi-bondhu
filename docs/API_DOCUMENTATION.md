# API Documentation — Platform (Studio) Endpoints

Base: same FastAPI app as the farmer API (`/api/...`). Auth: `Authorization: Bearer <JWT>`
(existing `/api/auth/token` flow). Workspace: `X-Workspace-Id` header selects the
workspace; omit it to use the caller's default workspace (auto-created for legacy
users). Foreign-workspace resources return **404**. Roles: `viewer` (read+chat),
`editor` (manage), `owner` (members/workspace delete).

Interactive OpenAPI remains at `/docs`.

## Workspaces — `/api/workspaces`
- `GET ""` list mine (with my role) · `POST ""` `{name}` · `GET/PATCH/DELETE /{id}`
- `GET /{id}/members` · `POST /{id}/members` `{username, role: editor|viewer}` (owner)
- `PATCH /{id}/members/{member_id}` `{role}` · `DELETE /{id}/members/{member_id}` (owner)

## Providers & models — `/api`
- `GET /presets` — provider presets (type, label, default base URL, key/base requirements)
- `GET/POST /providers` — connections. Create: `{name, provider_type, base_url?, api_key?, is_default?}`.
  Responses include only `has_api_key` + `api_key_hint` — never the secret.
- `GET/PATCH/DELETE /providers/{id}` — PATCH with `api_key` rotates the credential.
- `POST /providers/{id}/test-connection` — discovery probe where supported; otherwise states
  connectivity was *not* fully verified (no fake “ok”). Result persisted (`last_test_*`).
- `POST /providers/{id}/discover-models` — discovered `{model_id, display_name, capabilities}` (400 if unsupported).
- `GET/POST /models` (`?role=chat|embedding|rerank|vision|audio&provider_connection_id=`) —
  create: `{provider_connection_id? | provider_type?: local|mock, model_id, display_name?, role,
  capabilities?, context_limit?, max_output_tokens?, temperature?, embedding_dim?, input_price_per_1m?,
  output_price_per_1m?, is_default?, is_enabled?}`. Embedding role on Anthropic is rejected (no embeddings API).
- `GET/PATCH/DELETE /models/{id}` — one default per (workspace, role).

Provider types: `openai`, `openrouter`, `groq`, `ollama`, `vllm`, `custom`, `openai_compatible`,
`gemini`, `anthropic`, `huggingface`, `mock` (tests/demo), `local` (embeddings).

## Knowledge — `/api`
- `POST/GET /knowledge-bases` — create `{name, description?, tags?, embedding_model_config_id?, chunking_config?,
  crop_tags?, region?, season?, source_authority?, trust_level?}`; chunking
  `{strategy: fixed|recursive|paragraph|sentence, chunk_size, overlap}`; trust level
  `community|expert|verified|official` (default community). List supports `?archived=&q=&page=`.
- `GET/PATCH/DELETE /knowledge-bases/{id}` — detail includes stats (documents/ready/chunks/failed jobs)
  and agricultural provenance (crop tags, region, season, authority, trust level).
- `POST /knowledge-bases/{id}/documents/upload` (multipart `file`) → `{document, job}`; 409 on identical content in the KB.
- `POST /knowledge-bases/{id}/documents/text` `{title, text}` · `POST .../documents/url` `{url, title?}` (SSRF-guarded).
- `GET /knowledge-bases/{id}/documents?status=&page=` · `GET /documents/{id}` · `GET /documents/{id}/versions`
- `POST /documents/{id}/replace` (multipart) new version + job · `POST /documents/{id}/reindex` → reembed job · `DELETE /documents/{id}` (chunks+files removed)
- `PATCH /documents/{id}/review` `{review_status: draft|in_review|published|rejected, review_note?}` (editor) —
  records reviewer and timestamp; `rejected` documents are excluded from farmer retrieval.
- `GET /ingestion-jobs?status=&knowledge_base_id=` · `GET /ingestion-jobs/{id}` ·
  `POST /ingestion-jobs/{id}/retry` (failed only) · `POST /ingestion-jobs/{id}/cancel` (pending only)

Supported formats: PDF (pypdf), DOCX, TXT, Markdown, CSV, XLSX, HTML, JSON. Size cap: `KB_MAX_UPLOAD_MB` (default 25).

## Farmer feedback — `/api`
- `POST /feedback` (farmer, authenticated) `{query, answer?, rating: up|down, reason?:
  wrong|unsafe|unclear|not_local|helpful|other, comment?, sources?: [{chunk_id, title, score}],
  conversation_id?}` → `{id, rating, status}`. Stored in the caller's default workspace.
- `GET /feedback?rating=&status=&page=` (workspace member) → feedback queue with the exact
  question, answer, reason, comment and cited sources.
- `PATCH /feedback/{id}` `{status: open|resolved}` (editor) — curator acknowledgement.

## RAG & playground — `/api`
- `POST/GET/PATCH/DELETE /rag-configurations[/{id}]` — `{name, knowledge_base_ids, chat_model_config_id?,
  embedding_model_config_id?, reranker_model_config_id?, retrieval_method: dense|bm25|hybrid|keyword,
  top_k, similarity_threshold?, system_prompt?, temperature?, max_tokens?, query_rewriting?}`
- `POST /rag/retrieve` `{query, rag_config_id?, knowledge_base_ids?, method?, top_k?, similarity_threshold?,
  metadata_filter?, query_rewriting?}` → `{query, rewritten_queries, method, requested_method, reranked,
  knowledge_base_ids, results: [{index, chunk_id, document_id, document_title, score, dense_score,
  bm25_score, rerank_score, method, snippet, text, metadata}], stages}` — real measured scores only.
- `POST/GET /playground/conversations` · `GET/DELETE /playground/conversations/{id}` (messages included on GET)
- `POST /playground/conversations/{id}/chat` `{message, rag_config_id?, agent_id?, model_config_id?,
  knowledge_base_ids?}` → `{answer, citations, trace_id, token_usage|null, estimated_cost|null, latency_ms,
  total_latency_ms, provider_type, model_id, stages, rewritten_queries}`; 502 with `{message, trace_id}` on provider failure (user turn still persisted).
- `POST /playground/compare` `{message, model_config_ids[1..5], rag_config_id?, agent_id?, knowledge_base_ids?}`
  → per-model `{ok, answer|error, citations, token_usage, estimated_cost, latency_ms, trace_id}`.

## Agents — `/api/agents`
- `GET ""` (includes `allowed_tools`) · `GET /templates` · `POST /templates/seed` (idempotent agriculture templates)
- `POST/GET/PATCH/DELETE /agents[/{id}]` — `{name, description?, system_prompt?, provider_connection_id?,
  model_config_id? (chat|vision), knowledge_base_ids?, tool_names? ⊆ [kb_search, weather, water_balance,
  market, yield, diary], language, temperature?, max_tokens?}`. Chat via playground conversations with `agent_id`.

## Evaluations — `/api`
- `POST/GET /evaluation-datasets` · `DELETE /evaluation-datasets/{id}`
- `GET/POST /evaluation-datasets/{id}/items` — `{question, reference_answer?, expected_document_ids?,
  expected_chunk_ids?, metadata?}` (list paginated)
- `POST /evaluation-datasets/{id}/runs` `{rag_config_id?, model_config_id?, knowledge_base_ids?}` →
  `{run (pending, config_snapshot), job_id}`; executes in background worker.
- `GET /evaluation-runs`, `GET /evaluation-runs/{id}` — `metrics` include exact retrieval metrics plus
  labeled proxies (`answer_context_overlap_proxy`, `answer_reference_overlap_proxy`) and
  `metric_definitions`. No LLM-judge scores are produced.

## Workflows — `/api`
- `GET /workflows/node-types` → `["ingest_from_text","kb_retrieve","llm_generate","summarize","output"]`
- `POST/GET/PATCH/DELETE /workflows[/{id}]` — `graph: {nodes:[{id,type,config}], edges:[{source,target}]}`
  validated (types, ids, edges, acyclic) at save time.
- `POST /workflows/{id}/execute` `{inputs}` → `{execution, job_id}` · `GET /workflows/{id}/executions` ·
  `GET /workflows/executions/{id}` (per-node results incl. durations/errors).

## Observability — `/api`
- `GET /traces?operation=&status=&conversation_id=&agent_id=&q=&page=` · `GET /traces/{id}`
- `POST /traces/purge` `{older_than_days}` (editor+; audited)
- `GET /analytics/overview` — counts, traces by operation/model, reported-token totals
  (only provider-reported usage), recent failures + audit events.

## Errors

Consistent FastAPI/validation shapes inherited from the app (`{error, detail, code}` for domain
exceptions; `{detail}` for HTTP errors). Provider failures surface as sanitized messages — API keys
are never included. Unsupported capabilities (e.g. Anthropic embeddings, vision role on a text-only
adapter) return explicit 400s instead of silent fallbacks.
