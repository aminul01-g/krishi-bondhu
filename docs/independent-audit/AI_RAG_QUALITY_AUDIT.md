# AI / RAG Quality Audit

## Provider validation (live, Groq key supplied by the user)
- Connection test: **works** — discovery probe returns 11 models for this key
  (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, whisper variants, …).
- Chat generation: **works** — grounded answer with `[1]` citation, provider-reported
  tokens (313 prompt / 652 completion in the inspected trace), measured 6.2s latency.
- Capability honesty: Anthropic embedding role rejected at model creation with a clear
  message; Groq has no embeddings endpoint, so the KB uses the labeled Mock hashing
  embedder for the demo (a semantic embedder — OpenAI/Gemini/local — is a config change).
- Error sanitization: invalid keys surface as sanitized provider messages (401 body
  truncated, key never echoed — contract-tested + live-verified shape).
- Timeouts: adapter-level 60s; compare mode isolates per-model failures.
- Streaming: farmer SSE path exists (legacy); studio playground is non-streaming — gap.

## Controlled retrieval baseline (2026-12-07, live API)
KB: “Rice Advisory (Groq demo)” — 4 documents (stem-borer/fertilizer advisory, Aman
calendar, AWD irrigation, urea splits), 1 chunk each (1000-char default).
Queries: 8 judged (4 EN paraphrases + 4 Bengali) + 1 irrelevant probe. Top-K=3.
Embeddings: deterministic 64-d token-hashing **Mock** (lexical, not semantic — labeled).

| Method | Hit-rate@3 | MRR | Notes |
|---|---|---|---|
| dense (mock-hash) | **0.875** | 0.667 | Cosine over hashing vectors; paraphrase EN queries ranked well |
| hybrid (RRF) | **0.875** | 0.667 | Equalled dense here (BM25 component weak on paraphrases) |
| bm25 | 0.500 | 0.500 | Exact-token BM25 misses paraphrased/low-overlap queries |
| keyword | 0.500 | 0.500 | Token-overlap ≈ BM25 ranking at this corpus scale |

Full per-query evidence: `evidence/rag_baseline.json` (top titles per query per method,
irrelevant probe scores). Interpretation:
- With **semantic embeddings** (real provider/local), dense/hybrid should improve
  materially on paraphrase/Bengali queries; the mock embedder ceiling is lexical.
- BM25 underperforming paraphrases is expected, not a bug — but it does mean the
  default `hybrid` only wins because dense carries it at this scale. On keyword-heavy
  queries (names, doses, codes) BM25 remains the right component.
- Bengali queries: tokenization includes the Bengali block, so BM25/keyword/hash-dense
  all retrieve lexically when Bengali terms appear in docs; mixed EN/BN docs would
  degrade — untested, recorded as gap.

## Answer quality observations (live Groq gpt-oss-20b)
- **Faithfulness (manual check):** stem-borer answer tracked the source (traps per 0.1ha,
  5% threshold, urea splits, NPK ranges) with `[1]` citation; no invented prices/dates
  observed. Farmer safety guard appended DAE/pesticide-handling notes in both languages.
- **Context precision caveat:** with single-chunk documents there is no within-document
  ranking to judge; at realistic corpus sizes/chunk counts this baseline must be re-run.
  The in-app Evaluation module (expected doc/chunk ids + exact metrics) is the right
  harness; this audit’s script mirrors it externally.
- **Citation correctness:** citations are the retrieved chunk ids actually placed in the
  prompt context (by construction in `playground_service`), and the inspector shows the
  same chunks — no fabricated scores anywhere in the inspected flows.

## Agricultural intelligence validation
- Deterministic services (ET₀ irrigation, climate fallback) are formula-based and
  labeled (`source=climate_average` after this audit’s fix; NASA zeros no longer faked).
- LLM agronomy answers are **not expert-verified diagnoses**: the farmer flow appends
  DAE-confirmation safety notes, and image diagnosis carries uncertainty language in code
  (`mark_uncertain_diagnosis`) — but no accuracy measurement against expert labels exists.
  Do not market diagnostic accuracy until a labeled image set is evaluated.
- Bengali terminology: live Bengali answers were fluent and domain-appropriate in the
  inspected cases (blast/stem-borer, urea splits, AWD). No systematic terminology
  evaluation exists — gap recorded.

## Metrics not yet available (don’t claim them)
nDCG (needs graded relevance), context precision/recall & faithfulness/relevancy
LLM-judge scores (proxies are labeled token-overlap only), answer accuracy vs experts,
image-diagnosis sensitivity/specificity. The Evaluation module records config snapshots,
per-item retrieved ids and measured latencies so these can be added honestly later.
