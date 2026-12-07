# RAG Architecture

## Pipeline

```
Upload/URL/Text ─► validate (ext/size/sha256-duplicate) ─► store bytes
  ─► [job] parse ─► clean ─► chunk ─► embed (KB embedding model) ─► index chunks ─► ready
Query ─► (optional rewrite) ─► embed ─► dense cosine ─┐
                                   └► BM25 ────────────┴─► RRF fusion (hybrid)
                                   (keyword = token overlap fallback)
        ─► metadata filter / threshold ─► optional rerank ─► context [n] ─► LLM ─► citations + trace
```

Code: `backend/app/rag/` (`chunking.py`, `parsing.py`, `ingestion.py`,
`retrieval.py`, `resolver.py`, `url_fetch.py`, `storage.py`, `metrics.py`),
execution in `backend/app/services/playground_service.py` (also reused by
evaluations and workflows).

## Chunking (per knowledge base)

`chunking_config`: `strategy` ∈ `fixed | recursive | paragraph | sentence`,
`chunk_size` (chars, default 1000), `overlap` (default 150).

- **fixed** — hard windows with overlap.
- **recursive** (default) — paragraphs; long paragraphs broken into sentences, then hard-split; merged up to size with overlap tail.
- **paragraph** — whole paragraphs merged to size.
- **sentence** — sentences (incl. Bengali danda `।`) merged to size.

Changing chunking/embedding on a KB affects *future* ingests/re-indexes;
existing chunks are replaced atomically per document on re-ingest.

## Retrieval

| Method | Implementation | Notes |
|---|---|---|
| `dense` | Cosine over stored embeddings (query embedded with the KB/config embedding model) | Requires an embedding model; dimension mismatch is an error, never silently mixed |
| `bm25` | Okapi BM25 over chunk `search_text` | Real BM25 (k1=1.5, b=0.75), identical scores on SQLite/Postgres for the same corpus |
| `hybrid` | Reciprocal-rank fusion of dense + BM25 rankings | Falls back gracefully to whichever components exist |
| `keyword` | Token-overlap ratio | Used by the legacy fallback; labeled `keyword` in results |

Plus: metadata equality filters, similarity threshold (dense component),
top-K, multi-query merge for rewritten queries (dedupe by chunk, best score wins).

**Reranking** runs only when a reranker model is configured. Adapters that
don't implement reranking produce a `failed` stage note and keep the original
order — scores are never invented. The Mock adapter reranks by token overlap
(test/demo only).

**Query rewriting** (optional): one extra chat call asking for a search-query
rewrite; failures degrade to the original query and are recorded in stages.

**Parent-child / context compression**: not implemented in this iteration —
documented in the roadmap rather than faked.

## Vectors

Canonical embeddings live in `document_chunks.embedding_json` with the true
dimension recorded per chunk/KB. On Postgres, migration `0015` adds a
zero-padded `embedding_vector vector(3072)` mirror (+ HNSW cosine index),
written opportunistically during ingestion (failures there never fail the
job — canonical vectors remain authoritative). Search ranks from canonical
vectors so SQLite dev and Postgres prod produce identical results for the
same data; a future migration can move ranking into pgvector SQL once a
Postgres integration test environment exists.

Embedding dimension rules:

- First successful embed fixes `knowledge_bases.embedding_dim`; later
  ingests with a different dimension fail with an explicit message.
- Models without a configured embedding model still ingest (BM25/keyword
  retrieval works) and the UI/job result says so (`embedding_dim: null`).

## Citations & honesty rules

- Citations returned to clients are the exact retrieved chunks (ids, titles,
  scores, snippets) with `[n]` indices matching the prompt context.
- Token usage is `null` unless the provider reported it; estimated cost is
  `null` unless the user supplied pricing on the model config.
- The farmer orchestrator keeps its tool-provenance honesty (`simulated` flags)
  and agricultural safety guard on top of search results.

## Ingestion pipeline details

- Duplicate content (sha256) per KB → `409` with the existing document id.
- Replacement creates a new `DocumentVersion`; re-index replaces chunks for
  the current version only.
- Jobs: `pending → running → completed|failed`, stage+progress per step,
  `attempts/max_attempts` with automatic requeue, manual retry endpoint,
  idempotency keys (`ingest:<doc>:<version>:<embedding-model>`).
- URL ingestion: scheme allowlist, per-hop DNS public-address checks
  (private/loopback/link-local/reserved blocked), manual redirects (max 3),
  size cap (`KB_MAX_UPLOAD_MB`), textual content types only.
- Formats: PDF (pypdf), DOCX (stdlib zip/XML), TXT/MD, CSV, XLSX (openpyxl
  if present else stdlib zip/XML), HTML (BeautifulSoup, script/style stripped),
  JSON. Parsed once at upload for fail-fast validation, again in the job.

## Evaluation

Deterministic retrieval metrics from expected chunk/document ids
(`retrieval_hit_rate`, `recall_at_k`, `precision_at_k`, `mean_reciprocal_rank`)
plus labeled deterministic proxies for answer quality
(`answer_context_overlap_proxy`, `answer_reference_overlap_proxy`,
`citation_presence_rate`). Proxies are token-overlap checks, **not**
LLM-judge faithfulness scores, and every response carries
`metric_definitions` saying so. Runs snapshot KBs/method/models/prompt and
store per-item retrieved ids, answers, measured latency, and reported tokens.
