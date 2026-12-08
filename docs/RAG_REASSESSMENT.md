# RAG Reassessment

> Independent reassessment of Krishi Bondhu's retrieval-augmented generation layer.
> Read-only review of `backend/app/rag/`, `backend/app/services/playground_service.py`,
> `backend/app/intelligence/retrieval.py`, `backend/tests/test_platform_studio.py`,
> `docs/RAG_ARCHITECTURE.md`, `docs/independent-audit/AI_RAG_QUALITY_AUDIT.md`, and the
> saved baseline evidence in `docs/independent-audit/evidence/`.
>
> **Labels:** **[Verified]** observed in code; **[Measured]** from saved evidence;
> **[Estimate]** reasoned projection; **[Recommendation]** proposed; **[Unknown]** no
> evidence, with how to measure.

## 1. Executive summary

- The RAG pipeline is real end to end: parse → chunk → embed → index → retrieve →
  (optional rewrite/rerank) → context with `[n]` citations → LLM → trace. **[Verified]**
- The retrieval algorithms are genuine implementations, not placeholders: Okapi BM25,
  cosine similarity, and reciprocal-rank fusion. **[Verified]**
- The central architectural limit: retrieval loads **all** chunks for the workspace and
  knowledge bases into Python and scores them there. The pgvector column is written but
  never queried. Complexity is O(corpus) per query. **[Verified]**
- The 1000 → 600 chunk-size decision is supported by a saved, reproducible baseline on a
  single multi-section document, with important caveats (small query set, one document,
  mock/lexical embedder in most rows, first-heading attribution bias). **[Measured]**
- The chunk default is **not** fully consistent across the codebase: API-created KBs
  default to 600, but the ingestion job falls back to 1000 when a KB has no config, the
  system KB is seeded at 1000, and `docs/RAG_ARCHITECTURE.md` still documents 1000.
  **[Verified]**
- No expert-labeled retrieval or answer-quality dataset exists in the repository. The
  measured baselines are small internal pilots, not a quality benchmark. **[Verified]**

## 2. What the pipeline actually does

```
Upload / URL / text
  → validate (extension, size, sha256 duplicate)
  → store bytes + DocumentVersion
  → IngestionJob (pending → running → completed | failed, attempts/max_attempts)
  → parse → normalize whitespace → chunk → embed (optional) → index chunks
  → optional pgvector mirror (Postgres only, best effort)

Query
  → optional query rewrite (one extra chat call)
  → embed query (if an embedding model is configured)
  → dense cosine ┐
  → BM25         ├→ RRF fusion (hybrid) → threshold → optional rerank
  → keyword      ┘
  → context "[n] title: chunk" → LLM → answer + citations + AITrace
```

**[Verified]** in `app/rag/ingestion.py`, `app/rag/retrieval.py`,
`app/services/playground_service.py`, and `docs/RAG_ARCHITECTURE.md`.

Ingestion is genuinely asynchronous with stage/progress updates, per-attempt error
recording, automatic requeue, and a manual retry endpoint. Re-index replaces a
document's chunks atomically. **[Verified]** (`ingestion.py:82-268`,
`test_platform_studio.py:338-381`).

## 3. Retrieval algorithms: what is real

| Method | Implementation | Assessment |
|---|---|---|
| `bm25` | Okapi BM25 in Python, `k1=1.5`, `b=0.75`, IDF and length normalization (`retrieval.py:45-72`) | Real algorithm **[Verified]** |
| `dense` | Cosine over stored `embedding_json` vectors, dimension checked (`retrieval.py:34-42`, 161-196) | Real cosine; quality depends entirely on the embedder **[Verified]** |
| `hybrid` | Reciprocal-rank fusion, `k=60` (`retrieval.py:75-80`, 214-238) | Real RRF; unweighted, dense carried by whichever component ranks **[Verified]** |
| `keyword` | Query-token overlap ratio (`retrieval.py:205-212`) | Transparent fallback, not a relevance model **[Verified]** |

The Mock embedder is deterministic token hashing, explicitly lexical and not semantic
(`app/providers/mock.py:23-34`). Baseline rows that use it measure lexical matching only.
**[Verified]**

## 4. Storage and vector architecture

- Canonical embeddings live in `document_chunks.embedding_json` (JSON), with
  `embedding_dim` and `embedding_model` recorded per chunk. **[Verified]**
- On Postgres, migration `0015` adds `embedding_vector vector(3072)` plus an HNSW cosine
  index; ingestion zero-pads and mirrors embeddings into it on a best-effort basis
  (`ingestion.py:49-79`, `alembic/versions/0015_platform_ecosystem.py:61-64`).
  **[Verified]**
- Retrieval never references `embedding_vector`. The module docstring is explicit that
  search uses canonical JSON embeddings so SQLite and Postgres produce identical
  rankings (`retrieval.py:10-12`). **[Verified]**
- `_load_chunks` selects every chunk in the workspace/KB set, applies the metadata filter
  in Python, then tokenizes every chunk per query (`retrieval.py:114-133`, 157-159).
  Memory is O(chunks × embedding dim); time is O(chunks × average tokens) for BM25 plus
  O(chunks × dim) for cosine. **[Verified]**

**Consequence [Estimate]:** this design is fine for a demo and small workspaces, and will
degrade linearly as a workspace grows. No latency or memory benchmark exists in the
repository, so the crossover point is **[Unknown]**. Measure it before claiming a scale
limit: build corpora of 1k / 10k / 100k chunks at fixed chunk size and embedding dim,
then record p50/p95 retrieval latency and peak memory per method.

## 5. Chunking: evidence and the 600 default

`chunking.py` implements four real strategies (`fixed`, `recursive`, `paragraph`,
`sentence`) with overlap. Bengali danda `।` is treated as a sentence boundary
(`chunking.py:22`). **[Verified]**

`DEFAULT_CHUNK_SIZE = 600`, `DEFAULT_OVERLAP = 150`, with a code comment citing the
round-2 baseline (`chunking.py:15-19`). The knowledge-base API validates and defaults
`chunk_size` to 600 (`api/endpoints/knowledge.py:76-91`). **[Verified]**

Inconsistencies **[Verified]**:

- `ingestion.py:139` uses `cfg.get("chunk_size") or 1000`, so a KB row without a
  chunking config still ingests at 1000.
- `seed/system_kb.py:37,56` seeds the system KB at 1000/150.
- `docs/RAG_ARCHITECTURE.md:22` still says the default is 1000.

**[Recommendation]** Make `DEFAULT_CHUNK_SIZE` the single source of truth, remove the
`or 1000` fallback, re-seed/re-chunk the system KB, and update the architecture doc.
Changing chunking only affects future ingests; existing chunks require re-indexing.

## 6. Measured baselines (saved evidence)

### 6.1 Round 1 — four documents, one chunk each

Setup: 4 rice documents, 1 chunk each at 1000 chars, 8 judged queries (4 English
paraphrases + 4 Bengali) plus 1 irrelevant probe, top-3, 64-d hashing Mock embeddings.
Source: `evidence/rag_baseline.json`, summarized in `AI_RAG_QUALITY_AUDIT.md`. **[Measured]**

| Method | Hit-rate@3 | MRR |
|---|---|---|
| dense (mock hash) | 0.875 | 0.667 |
| hybrid (RRF) | 0.875 | 0.667 |
| bm25 | 0.500 | 0.500 |
| keyword | 0.500 | 0.500 |

### 6.2 Round 2 — one long document, chunking sweep

Setup: one ~5,200-char, 8-section document; 9 queries (8 English paraphrases + 1
Bengali); top-3; section attribution = first heading in a chunk; hashing-64 embeddings
for the dense rows, ONNX MiniLM for the semantic block. Source:
`evidence/rag_baseline_r2.json`. **[Measured]**

| Strategy @ size | Chunks | Dense hit/MRR | BM25 hit/MRR | Hybrid hit/MRR |
|---|---|---|---|---|
| fixed @400 | 10 | 0.667 / 0.611 | 0.889 / 0.722 | 0.889 / 0.704 |
| fixed @1000 | 4 | 0.333 / 0.333 | 0.333 / 0.333 | 0.333 / 0.333 |
| recursive @400 | 13 | 0.778 / 0.704 | 0.889 / 0.833 | **1.000 / 0.870** |
| recursive @1000 | 4 | 0.444 / 0.389 | 0.444 / 0.444 | 0.444 / 0.444 |
| paragraph @400 | 12 | 0.778 / 0.648 | 0.889 / 0.889 | 0.778 / 0.722 |
| paragraph @1000 | 4 | 0.444 / 0.389 | 0.444 / 0.444 | 0.444 / 0.444 |
| sentence @400 | 10 | 0.778 / 0.722 | 0.778 / 0.778 | 0.889 / 0.759 |
| sentence @1000 | 4 | 0.444 / 0.333 | 0.444 / 0.370 | 0.444 / 0.333 |

Semantic block (ONNX MiniLM, recursive):

| Size | Dense hit/MRR | BM25 hit/MRR | Hybrid hit/MRR |
|---|---|---|---|
| @400 | 0.889 / 0.889 | 0.889 / 0.889 | **1.000 / 0.944** |
| @600 | **1.000 / 0.870** | 0.889 / 0.889 | 1.000 / 0.926 |
| @1000 | 0.444 / 0.444 | 0.444 / 0.444 | 0.444 / 0.444 |

**Decision taken:** default 600, recursive strategy. Rationale recorded in the audit:
at 1000 chars multi-topic documents collapse to ~4 chunks spanning sections and roughly
halve hit-rate across every method; 400 was best on this set but risks over-fragmenting
longer prose, so 600 is the conservative step. **[Measured]** for the numbers;
**[Recommendation]** for the 600 choice (400 was equal or better on several rows).

## 7. What the baselines do and do not support

Supported:

- On one multi-section document, chunk granularity dominated embedder choice: every
  method collapsed to ~0.44 hit-rate at 1000 chars. **[Measured]**
- Semantic MiniLM embeddings beat hashing embeddings at 400–600 chars on this set.
  **[Measured]**
- BM25 underperforms on paraphrases by design; it remains the right component for
  names, doses, and codes. **[Measured]** / **[Verified]** conceptually.

Not supported:

- A general quality claim across crops, languages, document types, or real users
  (n=9 queries, one document, one annotator).
- Statistical significance: no confidence intervals were computed. With 9 queries, a
  difference of 0.89 vs 1.00 is one query. **[Unknown]** until CIs are reported.
- Bengali retrieval quality broadly: round 2 has a single Bengali query; round 1 has four.
- Context precision/recall: single-chunk or first-heading attribution makes them
  unmeasurable in these setups.

## 8. Dimensions not yet measured

| Dimension | Status | How to measure |
|---|---|---|
| nDCG@K | Absent | Needs graded relevance (0–3) per query-document pair; compute with the standard discounted-gain formula |
| Context precision / recall | Absent | Judge whether each retrieved chunk is needed to answer; average at K |
| Faithfulness / groundedness | Absent | Claim decomposition + support check against the cited chunks (human, or a judge calibrated to humans) |
| Answer relevance | Absent | Expert rubric or calibrated judge |
| Citation correctness | Absent | Per claim: is the cited chunk the evidence? Precision = correct citations / citations; recall = supported claims / claims |
| Bengali/mixed-script retrieval | Thin | Parallel BN/EN queries over the same corpus; report per-language metrics |
| Reranking gain | Absent | Same dataset with rerank on/off; paired comparison |
| Threshold calibration | Absent | Sweep the threshold, plot precision–recall against labeled relevance |
| Latency/cost at scale | Absent | Corpus-size sweep (see §4) with p50/p95 and token usage |

## 9. Citation correctness

Citations returned to clients are exactly the retrieved chunks placed in the prompt,
with matching `[n]` indices (`playground_service.py:257-271`). That is a sound
structural guarantee: no fabricated citation objects. **[Verified]**

What it does not guarantee is that the answer's claims are supported by the cited text.
A model can cite `[1]` for a claim `[1]` does not contain. That is a faithfulness
measurement, and it does not exist yet. **[Unknown]** / see §8.

## 10. Risks

- **Scale risk:** O(corpus) Python ranking with all chunks loaded per query. Fine now,
  unknown crossover later. **[Verified]** / **[Unknown]** threshold.
- **Default-embedder risk:** the demo path uses lexical hash embeddings, which look like
  semantic embeddings in the UI unless the label is read. **[Verified]**
- **Chunk-default drift:** three different defaults in code and docs. **[Verified]**
- **Evaluation risk:** tuning on a tiny pilot and presenting it as validation.
- **pgvector drift:** a mirrored column can silently diverge from canonical vectors;
  nothing reads it today, so no user impact yet, but a future switch to SQL ranking must
  verify parity. **[Recommendation]**

## 11. Recommendations, prioritized

1. **Unify chunk defaults** (code, seed, docs) and re-index the system KB.
   *Acceptance:* one constant, no `or 1000`, architecture doc matches.
2. **Add a Postgres-native retrieval path behind the existing interface:** pgvector for
   dense, `tsvector`/BM25 for lexical, with the portable Python path as the SQLite/test
   fallback. *Acceptance:* identical top-K (within a documented score tolerance) on a
   fixed corpus, and a measured latency improvement at 10k chunks.
3. **Build a real retrieval golden set** (see `AI_EVALUATION_STRATEGY.md`) with graded
   relevance and both Bengali and English queries before further tuning.
4. **Report confidence intervals** on every baseline claim; stop calling a 9-query pilot
   a benchmark.
5. **Measure faithfulness and citation correctness** on a labeled answer set.
6. **Evaluate reranking and query rewriting** only after the golden set exists.
7. **Keep the honest-provenance behavior:** scores are real, token usage is optional,
   proxies are labeled. This is a strength; do not regress it.

## 12. Open questions

- What is the actual p95 retrieval latency at 10k and 100k chunks in Postgres?
- Does pgvector HNSW ranking match canonical cosine ranking closely enough to switch?
- How much of the chunk-size effect persists with semantic embeddings on a multi-document
  corpus?
- Do Bengali queries need a dedicated tokenizer/normalizer beyond the current Bengali
  Unicode block regex?
