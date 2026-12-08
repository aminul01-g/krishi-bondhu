# Innovation Discovery (Mission Six)

**Date:** 2026-12-08 · **Catalog:** `IDEA_CATALOG.md` (30 ideas, I-01…I-30) · **Selection:** `IDEA_SELECTION_REPORT.md`

## How ideas were generated

1. **Dedupe first.** Prior missions already produced `docs/PRODUCT_IDEA_CATALOG.md`, `docs/innovation/IDEA_CATALOG.md`, `docs/innovation/INNOVATION_DISCOVERY.md`, and `FEATURE_ELEVATION_BLUEPRINT.md`. Every mission-six idea is classified **EXISTS / PARTIAL / NEW** against the code, so the catalog extends prior work instead of re-announcing it.
2. **Eight mandated dimensions** were searched: (A) agricultural intelligence, (B) multimodal/disease, (C) knowledge intelligence, (D) RAG/AI infrastructure, (E) data intelligence, (F) farmer experience/accessibility, (G) research/professional workflows, (H) ecosystem/integrations.
3. **Constraint applied throughout:** an idea only counts if it names the exact user workflow, the data it needs, and how its output is verified. "Add AI disease detection" style entries were rejected at generation time.
4. **Trust filter:** any idea that can emit a pesticide dose, a price, a weather claim, or a diagnosis must state its evidence source and its failure mode. Ideas failing this filter were downgraded regardless of novelty.

## Headline findings from discovery

- The scarcest resource is not features — it is **verified evidence**: live-provider proof, field-validated vision, expert-reviewed reference answers, and authoritative BD data feeds (see `DATA_SOURCE_REGISTER.md`). Several high-novelty ideas (full knowledge graph, autonomous agents) scored *lower* than unglamorous trust infrastructure because they multiply unverified outputs faster.
- **Bengali is a retrieval problem, not just a UI language.** Cross-lingual questions (Bengali question, English advisory corpus) are where dense multilingual embeddings matter most — and where this environment (no torch) cannot yet measure them. The ablation harness (Slice E) exists precisely to make that measurement routine once the model is present.
- **The farmer feedback loop is an underused asset.** Every thumbs-down with stored citations is a labeled knowledge-gap example. Wiring feedback/eval misses into gap detection (I-12) turns farming usage into corpus improvement without new farmer burden.
- **Contradictions are a feature of real agricultural corpora** (different regions/seasons/varieties legitimately differ). The opportunity is not auto-resolution but *surfacing candidates with provenance for experts* (I-04, implemented) — auto-merging recommendations would be unsafe.

## What mission six selected (summary; scoring in selection report)

Implemented core: evidence gate + abstention (I-01), photo-quality gate (I-02), NDCG + Bengali dataset + ablation (I-03), knowledge-intelligence scan (I-04). Prioritized next: metadata-aware farmer retrieval by default (I-05), feedback-driven gap reporting (I-12), guided voice flow (I-09). Experimental, eval-gated: knowledge-graph lite (I-08), citation verification (I-21), BD field-image validation set (I-30).

*Full per-idea problem/workflow/feasibility/risk detail: `IDEA_CATALOG.md`. Market/domain evidence behind the scoring: `MARKET_RESEARCH.md`, `AGRICULTURAL_DOMAIN_RESEARCH.md`, `COMPETITIVE_ANALYSIS.md`.*
