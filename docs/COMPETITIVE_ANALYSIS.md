# Competitive Analysis (Mission Six synthesis)

**Sources:** prior in-repo research (`docs/COMPETITIVE_PRODUCT_ANALYSIS.md`, `docs/INDEPENDENT_PRODUCT_RESEARCH.md`, `docs/innovation/MARKET_RESEARCH.md`) + code-verified capability comparison. Product facts change; re-verify before external claims. Classification per mission: **Standard / Incremental / Differentiated / Potentially-novel / Unvalidated hypothesis**.

## Landscape

| Category | Representative | Strength | Weakness vs Krishi Bondhu |
|---|---|---|---|
| Disease-ID apps | Plantix; PlantVillage-based apps | Trained classifiers, large label sets, polished photo UX | Lab-image domain shift to BD fields (I-30 unmeasured everywhere, including here); English-centric; no cited advisory chain |
| AI farming assistants | Generic LLM wrappers; regional agritech chatbots | Fluent Bengali possible | No workspace KB grounding, no trust levels, no abstention, provider lock-in |
| Govt/extension portals | DAE, BARI, BRRI, BADC websites/PDFs | Authoritative content | Static, unindexed for Q&A, no personalization, PDF-locked knowledge |
| Farm-management SaaS | Regional farm ERP apps | Records, inventory, payments | Weak/no AI knowledge retrieval; prices for larger farms |
| RAG dev platforms | Dify, RAGFlow, LlamaIndex apps | Pipeline UX, eval tooling | Not agriculture-aware (no season/region spine, no safety guard, no farmer surface) |
| Research assistants | Elicit/Consensus-class; NotebookLM-class | Paper QA | Not BD-field oriented; no district/season semantics |

## Capability classification of Krishi Bondhu (post mission-six)

| Capability | Class | Note |
|---|---|---|
| Bengali/English cited chat over curated KBs with trust badges | Incremental→Differentiated | Trust levels + feedback loop are uncommon together |
| Provider-neutral Studio (own keys, model roles, traces) | Standard in devtools, Differentiated in agri | Agri competitors rarely expose this |
| Evidence-quality scoring + abstention in farmer answers | **Potentially novel** (in agri-assistant category) | No evidence found of BD agri apps doing retrieval-evidence gating; claim scoped to researched set, not global uniqueness |
| Photo-quality gate before diagnosis | Incremental | Quality checks exist in photo apps; refusal-to-diagnose UX is rarer |
| Cross-document contradiction candidates (numeric, provenance) | Differentiated | Devtools do dedupe; agronomic contradiction surfacing is distinctive |
| Irrigation DP optimizer | Differentiated | Exact DP over 7-day horizon with rain probability (prior mission) |
| Yield RF / market Prophet | Standard (and synthetic-trained — labeled) | Not a differentiator until real data (D3) |
| Vision diagnosis accuracy | **Unvalidated hypothesis** | No field measurement exists (I-30) |

## Where competitors are ahead (honest)

- Trained vision classifiers with real benchmarks (PlantVillage lineage) vs our unmeasured tiers.
- Distribution/partnerships with extension systems and input dealers.
- Consumer polish/native apps in some markets.

## Where we can win without copying

Own the **trusted-knowledge operations loop**: institution curates → farmer asks in Bengali → evidence-weighted cited answer → farmer rates → curator fixes corpus (I-12). That loop, plus measurement (I-03), is defensible in a way a disease classifier clone is not.
