# Data Source Register

**Rule:** a source is listed with its *verified access mode*, never an assumed API. "Website exists" ≠ "API available" ≠ "licence to redistribute". Re-verify at access time; last in-repo verification is inherited from prior audits (`docs/AGRICULTURAL_DOMAIN_AUDIT.md`) and code inspection this mission. **No live data is fabricated anywhere in the product**: every dynamic value carries `source`, `simulated` flags, or freshness labels.

| Source | What it offers | Access mode (verified in-repo) | Freshness/coverage | Licence/usage note | Product use |
|---|---|---|---|---|---|
| NASA POWER | Agro-meteorology (temperature, radiation, rainfall) | Public API, implemented in `weather_service.py` | Daily, global grid | Free for research/use w/ attribution per NASA terms | ET₀/irrigation inputs; BD climate-average fallback when unreachable |
| Bangladesh climate normals | Monthly averages fallback | Hardcoded fallback dataset | Monthly, national | Internal fallback, labeled | Degraded-mode weather estimates |
| DAM / Agricultural Marketing Dept prices | Wholesale market prices | **Unverified as public API**; adapter pattern + seasonal fallback (`market_service.py`, `test_dam_adapter.py`) | Daily expected, availability varies | Verify terms before redistribution | Market trends; fallback clearly labeled |
| BMD | Official weather/seasonal outlooks | No implemented API integration found | — | Partnership required for feeds | Future (I-13); not claimed live |
| BBS | Agricultural statistics (area/production) | Publications/datasets, no API implemented | Annual | Verify per-dataset terms | Future analytics; not currently ingested |
| DAE/BARI/BRRI/BADC/SRDI publications | Advisories, manuals, soil/fertilizer guidance | PDFs/web pages — **candidate KB documents**, ingestion supported incl. URL fetch | Varies; version matters (I-29) | Per-document licence check required before seeding public KBs; attribution fields exist (authority/trust) | Starter corpus is hand-curated summary, not scraped institutional text |
| Built-in starter corpus | 14 bilingual advisory docs | In-repo (`knowledge_corpus.py`) | Static, national-level | Project-authored summaries | Farmer retrieval fallback + ablation corpus |
| Slice E eval dataset | 20 realistic questions w/ expected doc ids | In-repo JSON | Static v2026-12-08.v1 | Project-authored; reference answers need expert review | Evaluation/ablation only |
| PlantVillage / PlantDoc (research refs) | Lab/field leaf images + labels | Public research datasets (Kaggle/GitHub mirrors) | Static research releases | Per-dataset licences; **geographic domain shift to BD fields unproven** | Research reference for I-30; **not** trained on / not claimed accurate here |
| Hugging Face model hub | ViT disease models (Tier-1 vision) | Inference API, key-gated | Model-dependent | Per-model licence | Vision tier-1 when key configured |
| Open-Meteo / OpenWeatherMap | Forecast weather | Not integrated (`.env.example` has `WEATHER_API_KEY` placeholder) | — | API terms | Candidate for forecast-driven irrigation; unverified in this env |
| Provider model catalogs | Chat/embedding/rerank models | Implemented adapters + discovery | Live where keyed | Provider terms | Studio/farmer generation (Mock-proven, live-unverified) |

## Integrity rules applied

- Stale or simulated data is labeled in payloads (`simulated_data_used`, provenance `source`), never silently upgraded.
- Every external integration records: source, retrieval time (traces), update cadence (where known), geography, limitations (this table).
- User-uploaded documents (farmer/institution KBs) are workspace-isolated and never republished into the starter corpus without explicit curation.
