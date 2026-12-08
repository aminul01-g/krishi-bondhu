# Market Research (Mission Six synthesis)

**Provenance honesty:** This document synthesizes (a) prior-mission research already in-repo — `docs/INDEPENDENT_PRODUCT_RESEARCH.md` (304 lines), `docs/COMPETITIVE_PRODUCT_ANALYSIS.md`, `docs/AGRICULTURAL_DOMAIN_AUDIT.md`, `docs/innovation/MARKET_RESEARCH.md` — with (b) mission-six code-verified gaps. It was **not** re-verified with fresh web crawling in this session; institutional/price claims must be re-checked before external publication. Access-date discipline applies to any future refresh.

## Market shape (from prior research, consistent with code evidence)

- **Primary users:** smallholder farmers (Bengali-first, mobile, intermittent connectivity), agricultural students/researchers, extension staff, agri SMEs/NGOs. The farmer surface/Phone-first PWA already reflects this; Studio reflects the professional segment.
- **Demand drivers:** pest/disease identification speed, input-cost decisions (fertilizer/pesticide), weather risk (monsoon variability, floods/drought), market price opacity, and scarce extension-officer coverage (DAE human ratio).
- **Willingness-to-pay reality:** consumer farmers rarely pay directly; institutional buyers (NGOs, input companies, government programs, universities) fund platforms. Hence workspace/multi-tenant Studio is commercially load-bearing, not vanity.

## Competitive categories (see COMPETITIVE_ANALYSIS.md for detail)

AI farming assistants (Plantix-class), disease-ID apps (PlantVillage-derived), farm-management SaaS, government info portals (DAE/BARI/BRRI static content), generic LLM chatbots (no BD grounding), and horizontal RAG platforms (Dify/RAGFlow-class). **Underserved intersection:** Bengali-first cited answers over *institution-curated* BD knowledge + feedback-driven corpus quality + provider-neutral experimentation. That intersection is Krishi Bondhu's position.

## What users complain about (prior research + repo feedback-loop design)

1. Generic advice ignoring district/season/variety → motivates I-05.
2. Confident wrong answers with no sources → motivates I-01/I-21.
3. Diagnosis from bad photos → motivates I-02/I-30.
4. English-only or textbook Bengali → mixed-language handling in dataset (I-03) and voice (I-09).
5. Stale prices/weather presented as live → provenance labeling throughout; see DATA_SOURCE_REGISTER.

## Opportunity sizing logic for mission six

No defensible TAM number can be derived from repo-internal data, and none is invented here. Prioritization used *farmer-risk × evidence-readiness* instead of market-size speculation: trust/evidence infrastructure first (I-01…I-05), because every downstream feature's value is multiplied by whether its outputs can be trusted.

## Risks

- **Platform dependency:** LLM provider pricing/availability changes (mitigated by multi-provider adapters).
- **Data partnerships:** official BD feeds (DAM prices, BMD weather) may lack public APIs — plan assumes labeled fallbacks, not guaranteed feeds.
- **Trust incidents:** one confidently wrong pesticide answer can destroy adoption; safety guard + abstention are retention features, not compliance theater.
- **Device/connectivity:** voice/photo features must degrade gracefully (offline queue, quality gates, low-bandwidth PWA already present).
