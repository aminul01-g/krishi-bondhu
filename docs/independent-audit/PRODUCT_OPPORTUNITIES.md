# Product Opportunities — Prioritised

Scoring: user value / feasibility / cost / risk / differentiation (qualitative, evidence-based).
Only items 1–6 were implemented in this audit cycle; the rest are deliberately deferred.

## Implemented this cycle (evidence-backed)
1. **Farmer↔Studio coherence** — farmer chat uses the workspace Groq model + Bengali-script
   detection + traced runs. *Value: high (the farmer product actually gets better answers
   from the connection the user already made). Cost: low. Risk: low (fallback preserved).*
2. **First-run guidance** — Overview “Get started” checklist driven by live counts.
3. **Ingestion auto-polling** — KB pages update without manual refresh.
4. **Readable AI output** — markdown rendering, human token summaries, success notices.
5. **Dependency repair** — CrewAI ≥1.x lockfiles; the app now installs/imports from its
   own lockfiles (previously impossible).
6. **Hardening** — rate limits, atomic job claim, SQL allowlist, honest weather provenance.

## Next tier (high value, feasible next)
7. **Farmer-first onboarding fork + Bengali default** — intent choice (Farmer/Builder),
   Bengali UI default for farmer role, district/season context chips in chat.
   *Value high, cost medium (frontend), differentiation high.*
8. **Seasonal advisory surface** — weekly Bengali card from existing deterministic services
   (ET₀ irrigation window, climate normals labeled as such, crop calendar by month).
   Gives farmers a reason to return beyond chat. *Value high, cost medium.*
9. **Semantic embeddings by default in demos** — bundle guidance: connect Gemini/OpenAI
   for embeddings or use local MiniLM; show embedding-model impact in the baseline harness.
   *Value high for RAG quality; cost low (config/docs + clearer UI warnings when Mock selected).*
10. **pgvector-native ranking + Postgres CI** — move dense search to SQL ANN behind the
    existing interface; add PG service to CI running migrations + journey tests.
    *Value high at scale, cost medium, risk medium (needs PG test env).*
11. **LLM-judge evaluation (opt-in, labeled)** — faithfulness/relevancy with a configured
    evaluator model, cost displayed, results stored beside deterministic metrics.
    *Value high for researchers; must never replace the deterministic numbers silently.*
12. **Playground streaming** — SSE for studio chat reusing the farmer stream pattern.
7. **RAG templates** — shareable config bundles (chunking+retrieval+prompt per crop/domain)
    importable into a workspace. *Value medium-high for Audience C.*

## Bigger bets (only with commitment)
13. **Expert-reviewed knowledge packs** — DAE-style advisories as versioned, signed system
    KBs with review workflow. This is the moat if done credibly; expensive in partnerships, not code.
14. **Farmer voice loop** — Bengali STT/TTS already partially present; make voice the primary
    farmer input with photo-first disease reporting (with measured uncertainty).
15. **Public read-only knowledge APIs / shareable agents** — after API-token auth exists.
16. **Cost/latency analytics per model** — data already in traces; needs pricing discipline
    (user-supplied only) and good visualisation. Medium value.
17. **Parent-child retrieval + context compression** — only after a graded-relevance dataset
    exists to prove gains (nDCG), otherwise it’s sophistication theatre.

## Explicitly not recommended now
- Microservices / Redis-queue / vector-DB service sprawl (scale doesn’t justify it).
- More Studio pages/modules before farmer-loop quality and onboarding are fixed.
- LLM-judge scores presented as ground truth; diagnostic accuracy claims without labeled data.
- Rewriting the frontend to TypeScript wholesale (incremental at API boundary instead).
