# Agricultural Domain Research — Bangladesh (Mission Six synthesis)

**Provenance:** Built on prior in-repo audits (`docs/AGRICULTURAL_DOMAIN_AUDIT.md` 288 lines, `docs/INDEPENDENT_PRODUCT_RESEARCH.md`, `docs/USER_SEGMENT_ANALYSIS.md`) and code inspection. Institutional facts below must be re-verified at access time before external use; nothing here asserts a live API exists.

## Cropping system essentials encoded in the product

- **Seasons:** Kharif-I (Mar–Jun), Kharif-II (Jul–Nov, Aman rice transplanting mid-Jun–early Aug), Rabi (Nov–Mar, Boro rice planted Nov–Jan, wheat/mustard/potato). The starter corpus and `_season()` logic encode these; I-05 now filters KB retrieval by the farmer's season.
- **Rice dominance:** Aman/Boro/Aus systems drive most advisory content; stem borer, brown planthopper, blast, bacterial leaf blight are recurring corpus topics.
- **Water:** AWD (alternate wetting/drying) saves 15–30% water in Boro per corpus guidance; standing-water depth guidance is season-specific — a canonical example of why season-blind retrieval is unsafe.
- **Fertilizer:** split urea (basal/tillering/panicle initiation), soil-test-based balance, organic matter/compost for soil health (SRDI soil data is the authoritative direction — see DATA_SOURCE_REGISTER).

## Institutions (roles, not endorsements)

BARI (national agricultural research), BRRI (rice), BARC (coordination), DAE (extension — the farmer-facing channel and the product's escalation target), BMD (weather), BBS (statistics), BADC (inputs/seeds), SRDI (soil resources), agricultural universities (Sher-e-Bangla, BAUST/BUBT contexts), FAO/CGIAR initiatives. **None of these endorse Krishi Bondhu**; their publications are *candidate sources* subject to license/accuracy verification per-corpus.

## Farmer information problems (why features exist)

1. Extension coverage is thin relative to farmer count → scalable first-line answers with honest escalation (I-01, I-11).
2. Advice must be district/season/variety-specific → I-05, I-15.
3. Input safety (pesticide labels, doses, intervals, protective equipment) is regulated and local → `agricultural_safety` guard appends handling/verification notes; the system must never invent rates. Slice D flags divergent numeric recommendations for experts precisely because dose errors harm.
4. Weather/climate risk (monsoon onset variability, floods, salinity in coastal zones, drought in Barind) → provenance-labeled weather tools; never fabricated live data.
5. Market opacity at farmgate vs wholesale → trend + sell/hold aids with assumptions shown (I-14).

## Domain failure modes the product must communicate

| Failure | Mitigation shipped |
|---|---|
| Pesticide/fertilizer dose invention | Safety guard; abstention on weak evidence; contradiction candidates to experts |
| Disease misclassification (field vs lab images) | Quality gate (I-02), uncertainty language, "not a confirmed diagnosis" labeling; accuracy unclaimed (I-30) |
| Regionally wrong recommendation | I-05 context filtering; region/season tags on KBs/citations |
| Stale prices/weather as "live" | `simulated_data_used` + provenance fields; fallback labeling in services |
| Outdated guideline vs new one | Document versioning exists; claim-level timeline is I-29 |

## Open domain questions requiring partners/experts

- Expert review of the Slice E reference answers and of starter-corpus numeric guidance.
- Labeled BD field-photo set (I-30) with agronomist adjudication.
- District-level validation of planner windows and irrigation assumptions.
- Legal/licence status for republishing institutional PDFs in KBs (per-source, see register).
