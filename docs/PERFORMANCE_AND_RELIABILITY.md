# Performance & Reliability (measured, mission six)

All numbers below were **measured in this session** on this machine (SQLite dev backend + Vite frontend, Mock provider). They are not production benchmarks; corpus sizes are tiny where noted. Live-provider latency/cost could not be measured (no keys — D1).

## Retrieval (offline, starter corpus = 14 docs)

| Operation | Measured | Notes |
|---|---|---|
| Keyword retrieval (`RetrievalLayer._keyword_retrieve`) | ~0.2 ms/query | 14 docs; excludes embedding-model load (unavailable here) |
| BM25 scoring (`rag.retrieval.bm25_scores`, 14 docs) | ~0.3 ms/query | Python-computed over workspace chunk set by design |
| Evidence assessment (Slice A) | O(sources+traces), negligible | Pure function; unit-tested |
| Knowledge-intelligence scan | Regex over chunks; 2-chunk KB scanned interactively (<100 ms perceived) | Scales linearly with chunk text; no index needed at current sizes |

## End-to-end (browser simulation, Mock provider)

| Flow | Observed |
|---|---|
| Registration → Studio load (after B-02 fix) | Instant; 0 console errors; single workspace |
| Provider test-connection (Mock) | `ok` within ~2 s UI round-trip |
| Document ingestion (2 small text docs) | Jobs `completed · 100%` in ~2 s each created→finished (DB timestamps), mock embeddings dim 64 |
| Farmer chat (streaming) | Evidence badge appeared ~2–3 s after send (Bengali Q); English Q similar. Dominated by tool calls (weather) + Mock generation (trace `latency_ms` 0.13–0.15 = Mock generation stage only, **not** end-to-end) |
| Photo upload (dark 400×400) | Quality verdict + answer within ~9 s poll (includes orchestrator + Mock + TTS attempt) |
| Eval dataset seeding | 20 items created in one request; list rendered immediately |
| History persistence | Reload restored conversation (verified) |

## Reliability observations

- **B-02 race fixed & retested live** (see BUGS_AND_FIXES): first-load is now deterministic single-workspace.
- **Degradation paths observed working:** Redis absent → in-memory cache fallback warnings (dashboard/market) with continued 200s; embedding model absent → keyword fallback with warning (farmer corpus); vision tiers without keys → labeled offline text (now behind quality gate).
- **Job system:** ingestion lease/retry machinery unchanged; simulated docs completed first try. Failure-path reliability (worker crash mid-job) is covered by existing lease tests/design (`JOB_LEASE_SECONDS`), not re-demonstrated live this mission.
- **Streaming:** SSE chat with citation/tool events completed for all three farmer questions; no broken-stream defects observed in this run.

## Bottlenecks & scale honesty

- Python-side BM25/hybrid ranking is O(chunks) per query over the workspace set — fine at current corpus sizes (KBs of tens–hundreds of docs), needs pgvector/SQL ranking before institutional scale (I-20, D6).
- Farmer-corpus semantic embeddings load lazily and require torch + model download on first use (D7) — cold-start latency unmeasured here because the leg is unavailable in this env.
- Weather tool latency depends on NASA POWER network response (external); chat end-to-end will vary accordingly. No caching claim made beyond existing Redis layer (absent in sim).

## Cost

Mock provider = zero monetary cost; token usage in traces for Mock is provider-reported/mock-valued and was not used for pricing claims. Live-provider cost measurement requires keys + pricing config (I-26 budgets remain future work). No cost figures are asserted in this document.
