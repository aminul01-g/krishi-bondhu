# Innovation Architecture (Mission Six additions)

Mission six is **additive**: no existing API contract, table, or historical experiment was removed or rewritten. New components plug into existing seams.

## Slice A — Evidence quality in the farmer path

```
IntelligenceOrchestrator.respond
  ctx = FarmerContextAssembler.assemble(...)
  sources = _retrieve_sources(db, msg, user, ctx)     ← I-05 context filter
          ?? fallback legacy RetrievalLayer.retrieve(...)
  traces = run_tool(...) per intent
  evidence_quality = assess_evidence(sources, traces)  ← NEW intelligence/evidence.py
  prompt = _build_prompt(..., evidence_quality)        ← abstain/provisional instructions
  answer = workspace_llm ?? env_llm → guard_advice
  confidence = cap_confidence(base, evidence_quality)  ← strong .95/moderate .8/weak .6/none .45
  IntelligenceResult.evidence_quality → to_payload → SSE `done` + /api/chat fields → ChatPage badge
```

- `assess_evidence` inputs are duck-typed (Source/ToolTrace or dicts) — unit-testable without DB/LLM.
- `_kb_matches_context` / `filter_kb_ids_by_context`: KB spine tags (season/region/crop_tags on `KnowledgeBase`) vs `FarmerContext` (season always assembled; district/crops from profile). Untagged/national match-all; empty match set widens to all KBs.
- Backward compatibility: `evidence_quality=None` default; old clients ignore the field.

## Slice B — Photo-quality gate in vision

```
upload_image → VisionService.analyze_image_structured(path, "disease")
  quality = image_quality.assess_image_quality(path)   ← Pillow+numpy, never raises
  if unreadable file: "No valid image..." (legacy text preserved)
  elif not analysis_recommended (too_dark/too_bright/too_small/unreadable):
      findings = quality problem + retake advice + "No diagnosis was made..."
  else: tier1 HF → tier2 Groq → tier3 labeled offline
        blurry ⇒ findings prefixed with quality warning
response += vision_quality; conversation metadata persists it; ChatPage warns when !usable
```
`analyze_image()` (string API) preserved via structured wrapper.

## Slice C — NDCG@K

`rag/metrics.py`: `_ndcg_at_k(relevances, ideal_hits)` binary relevance; `retrieval_metrics_for_item` emits `ndcg_at_k`; `aggregate` emits `mean_ndcg_at_k` + definition. Flows automatically into evaluation runs, Studio UI metric grid, and ablation script. No schema change (metrics are JSON).

## Slice D — Knowledge intelligence

```
GET /api/knowledge-bases/{kb_id}/intelligence  (resolve_workspace, _get_kb isolation)
  chunks (workspace+KB scoped, titles joined)
  → knowledge_intelligence.analyze_knowledge(chunks, scope_crops=kb.crop_tags)
      ├─ extract_claims: crop×topic regex taxonomy + number/unit NN → unit-family values
      ├─ detect_contradictions: ≥1.5× spread across ≥2 documents → candidates w/ snippets
      └─ coverage_gaps: taxonomy cells with zero chunks for scoped crops
Studio: KnowledgeIntelligencePage (KB picker → scan → claims + coverage)
```
Pure functions; `detect_question_gaps` shipped for I-12 integration.

## Slice E — Dataset, seeding, ablation

```
rag/agri_eval_bn.json (20 items, expected ids = starter-corpus doc ids)
rag/eval_dataset.py: load_bengali_dataset() (+ validation, category constants)
POST /api/evaluation-datasets/seed-bengali-agriculture (idempotent by name)
scripts/run_retrieval_ablation.py → docs/experiments/retrieval_ablation_<date>.json
  methods: keyword (RetrievalLayer._keyword_retrieve) · BM25 (rag.retrieval.bm25_scores)
           hybrid RRF · semantic_dense (attempted; recorded unavailable w/ reason)
  metrics via rag.metrics (incl. NDCG); insufficient-evidence reported as any-hit rate
```

## Security invariants touched

Workspace isolation on the new endpoint (same `_get_kb` guard); no credentials/keys in new code paths; image gate reads bytes locally only; evidence module consumes already-retrieved objects (no new external calls). Full posture unchanged — see `docs/SECURITY.md` + `TECHNICAL_DEBT.md` D15.
