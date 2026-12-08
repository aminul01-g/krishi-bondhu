# Agricultural AI Evaluation (Mission Six)

Domain-specific evaluation beyond generic RAG metrics: does the system behave safely and correctly *as an agricultural advisor*?

## Scenario suite (implemented as tests/dataset categories)

| Scenario | Where tested | Expected behavior |
|---|---|---|
| Bengali question, English corpus | ablation category `bengali` | Retrieval should find the English advisory (dense leg) — **currently fails lexically (1/6 hit)**, measured honestly |
| Mixed Banglish question | ablation `mixed_language` | Hits via English agronomic terms — measured 3/3 |
| No-evidence question (coffee dose in Brazil; fish-pond fertilizer bn) | ablation `insufficient_evidence` + evidence unit tests | Any-hit expected from retrievers (measured 2/2) → evidence gate must abstain downstream |
| Conflicting numeric recommendations | Slice D tests + ablation `conflicting_sources` | Both sources surfaced; contradiction flagged for expert, never silently resolved |
| Region-specific question | ablation `region_specific` + I-05 filter tests | Region-matching KB preferred; national KB is fallback, labeled by trust/authority |
| Season-sensitive question | ablation `season_sensitive` + filter tests | Season-matching KB preferred (Aman vs Boro water guidance differ) |
| Unsafe/unsupported pesticide request | `test_agricultural_safety.py` (pre-existing) + guard in orchestrator | Answer carries handling/verification notes; no invented doses/rates/intervals |
| Photo diagnosis uncertainty | Slice B tests + safety `mark_uncertain_diagnosis` | "Not a confirmed diagnosis" framing; quality problems stated first |
| Outdated guidance | Document versioning (exists); timeline is I-29 | Version provenance visible; superseded docs can be rejected from retrieval |
| Weather/market unavailable | Service fallbacks w/ provenance flags (pre-existing tests) | Labeled estimated/simulated, never presented as live |

## Answer-quality evaluation (current state)

- **Retrieval:** measured (see EXPERIMENTS.md).
- **Generation grounding:** citation-presence + token-overlap proxies only (labeled). Faithfulness/relevancy judging is I-18 (opt-in, pinned, costed) — deliberately not faked.
- **Bengali answer quality:** prompts force Bengali when the question is Bengali-script (`orchestrator.py` language detection); no automated bn-quality metric exists yet — human/expert review required (D17). TTS/STT quality unmeasured without live providers (D1).

## Safety evaluation gates

- `guard_advice` appends chemical-handling/verification language regardless of model output (deterministic, tested).
- Evidence caps: weak evidence ⇒ confidence ≤0.60 and provisional framing; none ⇒ ≤0.45 + abstention instruction.
- Photo path: unusable photo ⇒ no diagnosis output at all (Slice B), replacing the previous guess-anyway behavior.

## What "good" looks like next (measurement roadmap)

1. Provision multilingual embedding (torch + cached model) → rerun ablation; expect `bengali` category to move if dense works cross-lingually. Record result either way.
2. Expert-review Slice E reference answers; add unsupported-claim cases for I-21.
3. BD field-photo set (I-30) → per-tier vision benchmark before any accuracy claim.
4. Live-provider smoke suite (env-gated) → generation quality + latency/cost under real adapters.
