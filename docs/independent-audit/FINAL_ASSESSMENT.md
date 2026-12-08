# Final Assessment (Independent, Evidence-Based)

Scale 0–5. 5 requires strong demonstrable evidence, not mere implementation.
“Initial” = start of this audit (post-first-build state). “Final” = after this cycle’s fixes.

| Dimension | Initial | Final | Evidence |
|---|---|---|---|
| Product strategy | 2 | 3 | Three audiences in one funnel; now documented with a prioritised strategy (farmer-first headline, Studio as power tool, org features deferred). Still one shared onboarding — intent fork not yet built. |
| User experience | 2 | 3 | Live-found blockers fixed (dashboard crash, forced logout, empty studio, raw markdown/JSON, stale ingestion). First-run checklist added. Mobile/a11y passes incomplete. |
| Visual design | 2 | 3 | Farmer identity strong; studio competent-but-generic. Token/markdown readability fixed; design-system extraction still pending. |
| Frontend architecture | 2 | 3 | Dual API clients unified in behaviour (workspace self-healing), shared `ui.jsx` helpers growing. Still JS, duplicated Tailwind patterns, no component tests for pages. |
| Backend architecture | 2 | 3 | Studio modules clean; farmer `main.py` monolith and triple LLM stacks remain debt. Worker claim + JSON-mutation bugs fixed. |
| AI infrastructure | 3 | 4 | Live Groq verified (discovery/chat/tokens), capability-honest adapters, encrypted BYOK. Missing: retries, studio streaming, rerank providers, fallback chains. |
| RAG quality | 2 | 3 | Controlled baseline measured (dense/hybrid 0.875 hit-rate with mock embeddings); farmer path now grounded in workspace LLM + system KB option. No graded relevance, no LLM-judge, Python-side ranking. |
| Agricultural intelligence | 2 | 3 | Bengali farmer answers live with safety guard; weather provenance honest after fix. No expert-labeled accuracy data; image diagnosis unmeasured. |
| Security | 3 | 4 | Encryption/isolation/SSRF/limits verified; this cycle: rate limits, SQL allowlist, whitespace validation, session hardening. Remaining: key-rotation for the Fernet key itself, PG-only paths untested in CI. |
| Reliability | 2 | 4 | 145 backend tests green incl. failure/retry journeys; atomic job claim; honest fallbacks. Single-process worker + no lease expiry remain. |
| Testing | 3 | 4 | 145 backend + 12 frontend tests, live browser acceptance rounds, controlled RAG baseline with saved evidence. No PG CI, no mobile device pass, no load testing. |
| Performance | 1 | 2 | Measured latencies exist (traces); no budgets/load tests; Python BM25/top-K scans unprofiled at scale. (Small honest bump: polling interval + claim path are sane, retrieval measured at demo scale.) |
| Documentation | 3 | 4 | Full audit set + prior docs; claims now tied to evidence files; known-defect notes (CrewAI pin) fixed in code and docs. |
| Product differentiation | 2 | 3 | BYOK + Bengali farmer + safety/provenance labelling is a real niche combination. Moat (expert-reviewed packs) not yet built. |

## Headline judgement
The product went from **“impressive surface, fragile seams”** to **“coherent, honest, demoable end-to-end”** in this cycle — every headline journey was executed live with a real provider key, and the farmer experience now actually uses the connection users configure. It is **not yet** an exceptional product: the farmer loop needs a mobile/Bengali-first redesign pass, RAG needs semantic-embedding baselines at realistic corpus sizes, and the legacy stacks (CrewAI personas, triple LLM layers, `main.py` monolith) remain the largest maintainability risks. Scores above deliberately cap at 3–4: existence of features was not counted as quality.

## Round-2 delta (farmer-first redesign + semantic baseline)

| Dimension | Round-1 final | Round-2 | Evidence |
|---|---|---|---|
| Product strategy | 3 | 3 | Intent fork shipped (farmer/builder/org routing + builder skip of farmer steps); strategy choice now embodied, but landing still leads with the farmer funnel for anonymous visitors. |
| User experience | 3 | 3 | Mobile overflow fixed (Playground), image-flow coherence fixed, screenshots before/after captured. Full device/a11y pass still incomplete — no score rise claimed. |
| Visual design | 3 | 3 | Seasonal advisory card + intent fork are coherent additions; studio remains generic-SaaS. No identity redesign attempted. |
| Agricultural intelligence | 3 | 3 | Image flow now Groq/orchestrator-backed with uncertainty copy; accuracy still unmeasured (no labeled image set), so no rise. |
| AI infrastructure | 4 | 4 | Farmer path now traced (`farmer_chat`) and workspace-routed; streaming/retry still absent. |
| RAG quality | 3 | 3 | MiniLM semantic baseline measured (hybrid 1.00 hit-rate @400–600 vs 0.44 @1000; chunk-size default tightened 1000→600 on evidence). Production quality still depends on the user's configured embedder, and ranking remains Python-side — measurement improved, ceiling unchanged. |
| Reliability | 4 | 4 | Regression suites green (145 backend + 15 frontend after Round-2 changes); atomic claim + rate limits added last round hold. |
| Testing | 4 | 4 | Screenshot evidence added; mobile viewport probes executed. Postgres CI still blocked (no Docker daemon). |

Round-2 did not inflate scores: the redesign is coherent and verified, but the remaining
gaps (mobile device pass, semantic ranking at scale, expert-labeled accuracy) are exactly
what would justify 4s/5s, and they remain open.
