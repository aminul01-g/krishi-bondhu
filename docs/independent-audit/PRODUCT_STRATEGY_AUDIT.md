# Product Strategy Audit

## The uncomfortable question
Krishi Bondhu currently tries to be three products at once:
**(A)** a BYO-model AI/RAG engineering studio, **(B)** a Bengali farmer assistant, and
**(C)** (implicitly) an agricultural knowledge organisation tool.
The code serves (A) competently, (B) unevenly, and (C) barely. The brand says (B);
the newest surface area is (A); the README leads with (B). That incoherence — not any
single bug — is the biggest product risk.

## Audience-by-audience reality check

### A. AI developers / researchers
- **Value today:** real multi-provider BYOK, KB ingestion, hybrid retrieval, retrieval
  inspector, traces, deterministic eval metrics, model comparison. This is a credible
  portfolio/homelab-grade RAG workbench.
- **Gaps:** no API keys/tokens for programmatic access (UI-only BYOK), no streaming in
  playground, no reranker provider, no LLM-judge eval, no experiment reproducibility
  bundles (config snapshots exist per eval run but not exportable), no pgvector-native
  ranking, single-process worker.
- **Verdict:** the strongest audience fit. Keep, but stop pretending it’s a hosted SaaS.

### B. Farmers
- **Value today:** Bengali chat persona, safety guardrails, localised deterministic tools
  (irrigation ET₀, market trends), offline PWA shell, voice/image entry points.
- **Gaps (evidence):** default UI language English; farmer chat originally ignored the
  user’s own Studio provider (“set env keys” error); weather evidence showed fake zeros;
  answers can be long/formatted for literate users, not voice-first/simple; no
  district/season personalisation surfaced prominently; image diagnosis uncertainty is
  handled but model quality unmeasured.
- **Verdict:** the farmer experience is a feature set in search of a farmer-first
  redesign. It should be the *default* face of the product (mobile, Bengali, ≤3 taps to
  ask), with Studio behind an explicit “AI Studio” door — which is now roughly true, but
  onboarding still dumps new users into account creation → farmer dashboard error states.

### C. Agricultural organisations / experts
- **Value today:** workspace sharing (owner/editor/viewer), KB documents with provenance
  metadata, system KB seed, agent templates.
- **Gaps:** no expert review/approval workflow, no content versioning UI, no publishing/
  sharing of assistants, no usage-per-member analytics, no source-quality signals.
- **Verdict:** today this is (A) with agricultural templates. Don’t market C until review
  workflow exists.

## Strategic recommendations (prioritised)

1. **Pick the primary promise:** “Bangladesh-first agricultural intelligence you can
   configure and trust” — farmer value as the headline, Studio as the power tool.
   Landing/onboarding should fork by intent (Farmer / AI developer / Organisation) within
   two screens; today both audiences share one funnel.
2. **Make the farmer loop undeniably good before adding Studio features:** Bengali-first
   defaults, voice in/out, photo question flow, district+season context chips, DAE
   escalation links. The workspace-LLM fix this audit shipped is a down payment.
3. **Keep Studio honest and deep rather than broad:** finish pgvector ranking, streaming,
   rerankers, LLM-judge as *opt-in labeled* eval, API tokens. Depth beats more pages.
4. **Cut or quarantine legacy weight:** CrewAI persona path, triple LLM stacks, unused
   Chroma, one-shot legacy conversations. Every retained legacy path is a second product
   to test and explain.
5. **Trust as the differentiator:** provenance labels (climate_average vs nasa_power,
   simulated flags), citations, uncertainty and safety notes are genuinely good —
   make them visible product features (“why should I trust this answer?” panel) instead
   of console-level details.
6. **Retention hook:** a farmer returns for seasonal, local, timely advice (crop calendar,
   weather window, market day), not for a chatbot. A weekly Bengali advisory surface
   (even rules-based from existing deterministic services) is a stronger loop than more
   chat features.

## What to stop doing
- Adding Studio modules (more pages) before fixing farmer-path coherence.
- Claiming capabilities (reranking, pgvector speed, vision diagnosis quality) beyond
  measured evidence.
- Maintaining parallel legacy + platform stacks for the same job (LLM calling, retrieval,
  conversations) without a dated removal plan.
