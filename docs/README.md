# Documentation Index

## Mission-six canonical set (2026-12-08, branch `mission/innovation-six`)

Start here for the current state of the product:

| Doc | Contents |
|---|---|
| [PROJECT_ASSESSMENT.md](./PROJECT_ASSESSMENT.md) | What exists today, measured baseline, honest gaps |
| [EXISTING_ARCHITECTURE.md](./EXISTING_ARCHITECTURE.md) | Topology, layers, data flows, deployment |
| [EXISTING_FEATURE_INVENTORY.md](./EXISTING_FEATURE_INVENTORY.md) | Every feature with verified status |
| [TECHNICAL_DEBT.md](./TECHNICAL_DEBT.md) | D1–D18 ranked debt/limitations |
| [INNOVATION_DISCOVERY.md](./INNOVATION_DISCOVERY.md) | How ideas were generated and filtered |
| [IDEA_CATALOG.md](./IDEA_CATALOG.md) | 30 ideas (I-01…I-30) with scores table |
| [IDEA_SELECTION_REPORT.md](./IDEA_SELECTION_REPORT.md) | Weighted ranking; 5 high + 3 medium + 2 experimental |
| [MARKET_RESEARCH.md](./MARKET_RESEARCH.md) · [COMPETITIVE_ANALYSIS.md](./COMPETITIVE_ANALYSIS.md) · [AGRICULTURAL_DOMAIN_RESEARCH.md](./AGRICULTURAL_DOMAIN_RESEARCH.md) · [TECHNICAL_RESEARCH.md](./TECHNICAL_RESEARCH.md) · [DATA_SOURCE_REGISTER.md](./DATA_SOURCE_REGISTER.md) | Research synthesis (provenance-labeled) |
| [INNOVATION_ARCHITECTURE.md](./INNOVATION_ARCHITECTURE.md) | Mission-six additions and their seams |
| [ML_ENGINEERING_DECISIONS.md](./ML_ENGINEERING_DECISIONS.md) · [EVALUATION_METHODOLOGY.md](./EVALUATION_METHODOLOGY.md) · [AGRICULTURAL_AI_EVALUATION.md](./AGRICULTURAL_AI_EVALUATION.md) · [EXPERIMENTS.md](./EXPERIMENTS.md) | ML decisions, metrics/protocol, domain safety scenarios, measured ablation |
| [USER_SIMULATION_AND_UX_TESTING.md](./USER_SIMULATION_AND_UX_TESTING.md) | Two live browser runs (personas, journeys, screenshots) |
| [BUGS_AND_FIXES.md](./BUGS_AND_FIXES.md) | B-01…B-06 with root causes, fixes, retests |
| [PERFORMANCE_AND_RELIABILITY.md](./PERFORMANCE_AND_RELIABILITY.md) | Measured timings and scale honesty |
| [IMPLEMENTATION_REPORT.md](./IMPLEMENTATION_REPORT.md) · [INNOVATION_PROGRESS.md](./INNOVATION_PROGRESS.md) · [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) | Delivery record, living log, backlog |

Artifacts: [`experiments/`](./experiments/) (date-stamped run outputs, e.g. `retrieval_ablation_2026-12-08.json`) · [`screenshots/`](./screenshots/) (live-app evidence from both simulation runs).

## Prior missions (preserved, still authoritative for their scope)

- Product/architecture evolution: `PRODUCT_VISION_V2.md`, `TARGET_ARCHITECTURE_V2.md`, `INFORMATION_ARCHITECTURE_V2.md`, `DESIGN_SYSTEM_V2.md`, `AGRICULTURAL_INTELLIGENCE_V2.md`
- Platform (Studio) build: `SYSTEM_ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `API_DOCUMENTATION.md`, `RAG_ARCHITECTURE.md`, `AI_PROVIDER_INTEGRATION.md`, `SECURITY.md`, `DEVELOPMENT_GUIDE.md`, `DEPLOYMENT_GUIDE.md`
- Audits & research: `PROJECT_AUDIT.md`, `ARCHITECTURE_AUDIT.md`, `AI_ARCHITECTURE_AUDIT.md`, `AGRICULTURAL_DOMAIN_AUDIT.md`, `INDEPENDENT_PRODUCT_RESEARCH.md`, `COMPETITIVE_PRODUCT_ANALYSIS.md`, `PRODUCT_IDEA_CATALOG.md`, `PRODUCT_PRIORITIZATION.md`, `USER_SEGMENT_ANALYSIS.md`, `UX_AUDIT.md`, `USER_ACCEPTANCE_TESTING.md`, `REASSESSMENT_BUG_TRACKER.md`, `FINAL_REASSESSMENT_REPORT.md`, `INDEPENDENT_TRANSFORMATION_REPORT.md`
- Innovation mission (irrigation optimizer etc.): [`innovation/`](./innovation/) — `INNOVATION_DISCOVERY.md`, `IDEA_CATALOG.md`, `IDEA_SELECTION_REPORT.md`, `INNOVATION_ARCHITECTURE.md`, `MARKET_RESEARCH.md`, `EVALUATION_REPORT.md`, `IMPLEMENTATION_REPORT.md`
- Independent audit evidence: [`independent-audit/`](./independent-audit/)
- Root-level: `../FEATURE_ELEVATION_BLUEPRINT.md`, `../DEPLOYMENT.md`, `../README.md`

**Rule of the road:** canonical mission-six docs above describe *current* state; prior docs are historical evidence and are not rewritten. When they disagree, code + mission-six assessment win.
