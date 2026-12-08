# Agricultural Intelligence V2

> **Status: proposal.** Nothing in this document is implemented. It defines the
> agricultural knowledge spine and the product/engineering direction for a reviewed,
> provenance-tracked advisory system. Labels: **[Verified]** current-state fact;
> **[Recommendation]** proposed design; **[Estimate]** projection; **[Unknown]** open.

## 1. Vision

Krishi Bondhu should give a farmer an answer that is **grounded, locally appropriate,
safely bounded, and traceable to a source a human expert has reviewed** — in Bengali,
with the data's uncertainty stated. The knowledge spine is the part that makes this
credible: a reviewed corpus with provenance and trust levels, crop/region/season
metadata, agricultural evaluation datasets, and a farmer feedback loop.

Today the assistant has a 14-document starter corpus and user-uploaded knowledge bases,
with no review status or trust metadata (`intelligence/knowledge_corpus.py`,
`seed/system_kb.py`). **[Verified]** V2 turns knowledge from "whatever was retrieved"
into "what has been reviewed for this crop, place, and season."

## 2. Why V2

| Gap today | Evidence | Consequence |
|---|---|---|
| No trust level on documents | `Document.doc_metadata` is free JSON; no review fields | A farmer answer cannot distinguish DAE guidance from a random upload |
| No expert review workflow | No reviewer role or review table | Unreviewed content is cited with the same authority as reviewed content |
| No crop/region/season metadata | Uploaded docs get `doc_metadata={}`; chunks carry only filename/source URL/type/version/embedding model | Retrieval cannot filter by context; a national advisory may be served for the wrong season |
| Starter corpus is untraceable | 14 curated docs with no author/source/date | Cannot be audited or updated safely |
| No agricultural evaluation dataset | No expert-labeled set in the repo | Accuracy, faithfulness, and safety are unmeasurable |
| Feedback is not captured as data | No farmer correction loop tied to the corpus | Mistakes do not become reviewed improvements |
| Vision/agronomy claims unvalidated | No labeled image set; synthetic yield data | The product cannot honestly claim diagnostic accuracy |

## 3. Design principles

1. **Provenance over volume.** One traceable, reviewed advisory beats a hundred anonymous chunks.
2. **Review before publication.** Draft → reviewed → published; published is the only
   state citable to farmers for high-risk advice.
3. **Context is a filter, not a prompt hint.** Crop, region, season, and language are
   enforced in retrieval, not merely mentioned to the LLM.
4. **Safety by construction.** High-risk categories (pesticides, doses, emergencies,
   credit) have explicit gates and escalation, not just appended notices.
5. **Bengali-first, bilingual where useful.** Every published item has a Bengali answer
   and, where possible, an English source text.
6. **Measure before claiming.** Every quality statement links to an evaluation artifact
   (`AI_EVALUATION_STRATEGY.md`).
7. **Human authority and additive migration.** The system advises; a DAE officer or qualified agronomist remains the authority for high-risk decisions. Extend the existing platform models and RAG service rather than building a parallel stack.

## 4. Knowledge and trust model

### 4.1 Source authority tiers

| Tier | Source type | Examples | Default use |
|---|---|---|---|
| A | Official government | DAE, BARI, BRRI, Ministry of Agriculture, Krishi Call Centre | May support high-risk advice after review |
| B | Peer-reviewed / official extension | Journals, university extension bulletins, FAO | May support high-risk advice after review |
| C | Validated NGO/INGO or practitioner material | BRAC, CIMMYT local guides with named authors | General advice; high-risk only with A/B corroboration |
| D | Community / farmer-contributed | Q&A, local experience | Context only; never cited as authority |
| E | Model-generated | LLM drafts, synthetic summaries | Never cited; must be anchored to A–D sources |

### 4.2 Review states

```
draft ──review──► reviewed ──publish──► published ──expire──► deprecated
  ▲                   │                    │
  └─────reject────────┘                    └──re-review──► reviewed
```

- **draft:** ingested, not checked. Retrievable only for Studio/internal inspection,
  never cited to a farmer as authority.
- **reviewed:** an identified reviewer has checked content, Bengali terminology, and
  safety; still not the final publication state.
- **published:** approved for farmer citation, with reviewer, date, validity window, and
  source tier recorded.
- **deprecated:** superseded or expired; excluded from farmer retrieval, kept for audit.

### 4.3 Trust policy (what may be cited for what)

| Question risk | Minimum citation | Behavior |
|---|---|---|
| General agronomy, schemes | Published tier A–C | Answer with citations |
| Pesticide selection/dose, emergencies, credit/insurance | Published tier A or B, or explicit escalation | Answer + expert confirmation, or abstain and refer |
| Unknown crop/region/season coverage | Any published source, clearly scoped | Answer with "general guidance" label |
| No published source | None | Abstain; refer to DAE/16123; never invent |

A high-risk answer without a published A/B source must not contain a specific dose or
product instruction. **[Recommendation]**

### 4.4 Metadata per item

Required: `crop[]`, `region` (national / district / upazila, with a default), `season[]`
(rabi, kharif, aman, boro, summer, monsoon…), `language`, `source_url`, `source_tier`,
`source_id`, `license`, `valid_from`, `valid_to`, `reviewed_by`, `reviewer_credential`,
`reviewed_at`, `trust_level`, `supersedes`, `risk_class`. Optional: pest/disease tags,
variety, soil type, irrigation method, Bengali glossary terms.

## 5. Data model (proposal)

Reuse the existing `Document`, `DocumentChunk`, and `KnowledgeBase` tables; add
first-class fields rather than hiding everything in JSON, because retrieval must filter
on them in SQL.

```
knowledge_sources
  id, name, publisher, source_tier, url, license, contact, created_at

documents (extend existing)
  + source_id FK, trust_level, crop_tags, region_code, season_tags, language,
  + valid_from, valid_to, reviewed_by, reviewed_at, risk_class, supersedes_document_id

document_reviews
  id, document_id, version, reviewer_id, decision(approve|reject|changes),
  checklist JSON (content, dose, bengali, safety, citation), notes, created_at

document_chunks (extend existing chunk_metadata convention)
  + trust_level, source_tier, crop_tags, region_code, season_tags, language
  (denormalized for retrieval filters; refreshed on re-index)

farmer_feedback
  id, user_external_id_hash, conversation_id, message_id, signal
  (helpful|wrong|unsafe|missing_context), comment, crop, district, created_at,
  triage_status, resolution, linked_document_ids, evaluation_item_id

evaluation_items
  id, dataset_id, question, language, crop, region, season,
  expected_document_ids, relevance_grade, reference_answer, evidence_spans,
  safety_class, source(provenance), annotator, created_at
```

Migration is additive (Alembic), and the existing `metadata_filter` in
`rag/retrieval.py` already supports equality filters on chunk metadata; it needs the
fields above to be written at ingestion and a policy layer on top.

## 6. Review workflow

1. **Intake and triage.** Register a source (tier, license, owner), ingest text with its
   URL and checksum, then set crop/region/season, risk class, language, validity window,
   and duplicate/supersession status.
2. **Expert review.** A credentialed reviewer checks: agronomic correctness, dose and
   label alignment, Bengali terminology, citation completeness, safety language.
3. **Sign-off.** Publish (or reject/request changes). High-risk items require a second
   reviewer or a named DAE contact. **[Recommendation]**
4. **Serve.** Retrieval policy uses only published items for farmer answers.
5. **Monitor.** Farmer feedback, seasonal expiry, and source updates trigger re-review.
6. **Deprecate.** Superseded items stop being cited but remain auditable.

Roles: contributor, reviewer (domain credential required), publisher, admin. Every
action is audited. Suggested SLAs **[Recommendation]**: high-risk corrections within 72
hours; seasonal items re-reviewed before each season; every item has a validity date.

## 7. Retrieval policy

```
query + farmer context
  → detect crop / region / season / language / risk
  → hard filters: trust=published, crop ∈ {detected, general},
                  region ∈ {district, national}, season ∈ {current, all}
  → hybrid retrieval (dense + BM25 + RRF) on the filtered set
  → trust-aware ordering (source tier, recency, review date)
  → conflict check across top sources
  → context assembly with trust labels
  → answer contract + safety gate
  → abstain/escalate if insufficient
```

- Trust boosts must be evaluated, not assumed; keep the raw score visible in traces.
- **Conflict detection:** if two published top sources disagree on a dose or a
  recommendation, the answer must say so and escalate rather than average or pick one.
- **Abstention:** no published high-risk evidence → refuse the specific instruction and
  give the escalation path.
- **Context:** include `[n] title (trust, reviewed date, region)` in the prompt so the
  model can qualify claims. Multilingual retrieval is evaluated per language, not
  assumed from an English average.

## 8. Answer contract

Every farmer answer should be a structured object, rendered into Bengali:

```
{
  "answer_bn": "...",
  "answer_en": "...",                    // optional
  "citations": [
    {"index": 1, "document_id": "...", "title": "...",
     "trust_level": "published", "source_tier": "A",
     "region": "BD", "reviewed_at": "..."}
  ],
  "data_used": [
    {"tool": "water_balance", "source": "nasa_power", "simulated": false}
  ],
  "uncertainty": {"level": "medium",
                  "basis": "weather fallback used; no field soil test"},
  "safety": {"requires_expert_confirmation": true,
             "reason": "pesticide dose",
             "helpline": "16123"},
  "escalate": false
}
```

- `uncertainty.level` is ordinal with a stated basis; no numeric confidence unless it is
  calibrated and measured.
- `safety.requires_expert_confirmation` is a gate: the UI must show it before any
  actionable chemical step.
- Citations must include the trust metadata the UI displays.

## 9. Farmer feedback loop

Signals: helpful / not helpful, "this is wrong", "this is unsafe", missing context,
crop photo, follow-up question.

Loop:

1. Capture signal with conversation and answer id (no extra PII; hash the user id).
2. Auto-triage: safety signals first; cluster by crop/topic/document.
3. Expert queue: reviewer decides correct / escalate / no action; links affected docs.
4. Fix: update the document, publish a new version, or deprecate.
5. Close the loop: surface the correction, and convert resolved cases into evaluation
   items (with consent and redaction) so the same error is caught by regression tests.

Metrics: feedback rate per conversation, safety-feedback share, median triage time,
resolution rate, number of regression items added, recurrence rate of the same issue.

## 10. Evaluation integration

- Each reviewed Q&A pair is a candidate evaluation item with expected document ids and
  graded relevance; publish gates run a retrieval smoke test on it before it goes live.
- Model/prompt changes must pass the frozen evaluation set (`AI_EVALUATION_STRATEGY.md`).
- The corpus coverage matrix (crop × region × season) is itself a reported metric, not a
  marketing claim.

## 11. Platform prerequisites

These are engineering dependencies, not optional nice-to-haves:

- **One adapter path.** All LLM/embedding calls through `app/providers` +
  `app/rag/resolver.py`; legacy environment provider represented as a system connection.
- **CrewAI removed.** Personas become Agent Studio configurations executed by the
  orchestrator. See `AI_ARCHITECTURE_AUDIT.md`.
- **Tracing and isolation.** Every farmer generation records provider, model, retrieved
  chunks with trust labels, tool provenance, and safety actions; workspace isolation and
  encryption are preserved for new tables and endpoints.
- **Real streaming** if latency is a farmer-experience goal; post-hoc chunking is not
  streaming.

## 12. Implementation roadmap

| Phase | Deliverable | Acceptance criteria |
|---|---|---|
| 0 | Schema + trust labels on the system corpus | Every seeded document has source, tier, trust=draft, crop/region/season; migration is additive and reversible |
| 1 | Review workflow (API + minimal UI) | Reviewer can approve/reject with a checklist; audit trail exists; 20 pilot docs reach published |
| 2 | Retrieval policy | High-risk queries never cite draft/unpublished; metadata filters are enforced and tested; conflict detection surfaces disagreement |
| 3 | Answer contract + safety gate | Structured answers with citations/trust/uncertainty; chemical advice requires confirmation; no dose without a published A/B source |
| 4 | Evaluation datasets per crop/region | Expert-labeled retrieval + answer sets with agreement reported |
| 5 | Feedback loop | Farmer signals triaged, resolved, and linked to corpus changes and regression items |
| 6 | Partner scale | Licensed sources, review SLAs, coverage targets reported honestly |

Phases 0–6 are **[Recommendation]**. Phase 0 should follow the adapter convergence so
there is one generation path to trace.

## 13. Success metrics

| Metric | Definition | Target |
|---|---|---|
| Coverage | Share of in-scope crop × region × season cells with ≥1 published doc | Team-set, reported per cell |
| Freshness | Share of published docs inside their validity window | 100% of high-risk docs |
| High-risk grounding | Share of dose/emergency answers citing a published A/B source or escalating | 100% (hard gate) |
| Citation correctness | Correctly cited claims / cited claims on the eval set | Baseline then target |
| Expert agreement | κ/α between reviewers | Reported, ≥0.6 recommended |
| Farmer resolution | Feedback items closed with a corpus or answer fix | Baseline then target |
| Time-to-review | Median days from intake to publish | Team-set |
| Abstention appropriateness | Correct refusal on unanswerable/unsafe items | Baseline then target |

All targets are **[Recommendation]** until a baseline exists; none is a measured result.

## 14. Risks and non-goals

Risks:

- **Expert bottleneck:** credentialed reviewers are scarce. Mitigate with tiered review
  (high-risk full review, low-risk sampled) and partner organizations.
- **Liability:** a published dose can cause harm. Mitigate with legal review, explicit
  disclaimers, confirmation gates, and escalation.
- **Licensing:** government/NGO content may not be redistributable. Register licenses at
  intake; do not ingest without permission.
- **Staleness and conflict:** agricultural guidance expires with seasons and policy, and
  official sources can disagree. Validity dates, re-review, and conflict surfacing are
  mandatory; never silently choose one authority.
- **Over-trust and scope creep:** a polished Bengali answer can look more certain than it
  is, and the spine is a workflow/data problem, not a reason to build a new vector
  database. The answer contract must carry uncertainty and trust visibly.

Non-goals: replacing DAE, autonomous diagnosis, auto-publishing model-generated content,
scraping without license, or claiming field-validated accuracy before field validation.

## 15. Open questions

- Which institution(s) will supply reviewed content, and under what agreement?
- Who is accountable for a published advisory: the reviewer, the organization, or the platform?
- Is Bengali the source language of review, or is English source text translated and then reviewed?
- What legal entity and disclaimers are required before serving doses to farmers?
- How are farmer corrections verified when the farmer may be wrong?
