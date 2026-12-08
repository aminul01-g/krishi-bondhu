"""IntelligenceOrchestrator — the brain of Phase 0.

Flow for every query:
  1. Assemble farmer context (profile + GPS + diary + memory + season).
  2. Retrieve relevant knowledge via RAG (cited as [n]).
  3. Classify intent -> call real domain-service *tools* for live evidence.
  4. Synthesize a grounded, cited answer with the LLM.
  5. Return a structured :class:`IntelligenceResult` (answer + sources +
     tool_traces + confidence + simulated-data flag).

This replaces the old "raw message -> single LLM call" path with one that is
context-aware, tool-augmented, and honest about data provenance.
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional

from app.intelligence.evidence import assess_evidence, cap_confidence
from app.intelligence.farmer_context import FarmerContextAssembler
from app.intelligence.intent import classify_intent
from app.intelligence.retrieval import get_retrieval_layer
from app.intelligence.schemas import FarmerContext, IntelligenceResult, Source, ToolTrace
from app.intelligence.tools import run_tool
from app.services.agricultural_safety import guard_advice

logger = logging.getLogger("IntelligenceOrchestrator")

_NATIONAL_REGIONS = {"", "bangladesh", "national", "all", "countrywide"}


def _kb_matches_context(meta: dict, ctx) -> bool:
    """True when a KB's crop/region/season tags don't conflict with the
    farmer's assembled context. Untagged dimensions always match; a
    national-scope KB matches every district."""
    if ctx is None:
        return True
    kb_season = str(meta.get("season") or "").strip().lower()
    season = str(getattr(ctx, "season", None) or "").strip().lower()
    if season and kb_season and season != kb_season:
        return False
    kb_region = str(meta.get("region") or "").strip().lower()
    district = str(getattr(ctx, "district", None) or "").strip().lower()
    if district and kb_region and kb_region not in _NATIONAL_REGIONS and kb_region != district:
        return False
    crops = [str(c).strip().lower() for c in (getattr(ctx, "crops", None) or []) if str(c).strip()]
    if crops:
        tags = [str(c).strip().lower() for c in (meta.get("crop_tags") or []) if str(c).strip()]
        if tags and not (set(tags) & set(crops)):
            return False
    return True


def filter_kb_ids_by_context(kb_ids, kb_meta: dict, ctx) -> list:
    """Restrict KBs to context matches; widen to all KBs if nothing matches
    (filtering must never turn a usable corpus into an empty one)."""
    ids = list(kb_ids or [])
    if ctx is None or not ids:
        return ids
    matched = [i for i in ids if _kb_matches_context(kb_meta.get(i, {}), ctx)]
    return matched or ids


class IntelligenceOrchestrator:
    def __init__(self):
        self.retrieval = get_retrieval_layer()

    async def _retrieve_sources(self, db, message: str, user_id_int: int, ctx=None) -> List[Source]:
        """Workspace-KB retrieval (BM25/hybrid over persisted chunks).

        Active only when KB_RAG_ENABLED=true. Includes the user's own
        knowledge bases plus the seeded system KB. Any failure (or no hits)
        returns [] so the caller falls back to the legacy corpus layer.
        """
        import os

        if os.getenv("KB_RAG_ENABLED", "").strip().lower() not in ("1", "true", "yes"):
            return []
        try:
            from sqlalchemy import select as _select

            from app.core.platform_deps import ensure_default_workspace
            from app.models.db_models import User as _User
            from app.models.platform_models import SYSTEM_WORKSPACE_ID, KnowledgeBase as _KB
            from app.rag.retrieval import retrieve_chunks as _retrieve

            user_row = (await db.execute(_select(_User).where(_User.id == user_id_int))).scalars().first()
            kb_ids: list[str] = []
            if user_row is not None:
                ws = await ensure_default_workspace(db, user_row)
                rows = (
                    await db.execute(
                        _select(_KB.id).where(
                            _KB.workspace_id.in_([ws.id, SYSTEM_WORKSPACE_ID]),
                            _KB.is_archived.is_(False),
                        )
                    )
                ).all()
                kb_ids = [r[0] for r in rows]
            else:
                rows = (
                    await db.execute(_select(_KB.id).where(_KB.workspace_id == SYSTEM_WORKSPACE_ID, _KB.is_archived.is_(False)))
                ).all()
                kb_ids = [r[0] for r in rows]
            if not kb_ids:
                return []
            # BM25 ranking is portable and needs no embedding model.
            # retrieve_chunks filters by a single workspace_id; run per-workspace
            # (user ws + system ws) and merge by score.
            merged: dict[str, object] = {}
            workspaces_seen: list[str] = []
            if user_row is not None:
                workspaces_seen.append(ws.id)
            if SYSTEM_WORKSPACE_ID not in workspaces_seen:
                workspaces_seen.append(SYSTEM_WORKSPACE_ID)
            # Provenance metadata per knowledge base, attached to each citation.
            kb_meta: dict[str, dict] = {}
            kb_rows = (
                await db.execute(
                    _select(
                        _KB.id, _KB.trust_level, _KB.source_authority, _KB.region, _KB.season,
                        _KB.crop_tags,
                    ).where(_KB.workspace_id.in_(workspaces_seen))
                )
            ).all()
            for kb_row in kb_rows:
                kb_meta[kb_row[0]] = {
                    "trust_level": kb_row[1],
                    "authority": kb_row[2],
                    "region": kb_row[3],
                    "season": kb_row[4],
                    "crop_tags": kb_row[5] or [],
                }
            # Region/season/crop-aware selection (I-05): prefer KBs whose
            # spine tags match this farmer's context; widen gracefully.
            allowed_kb_ids = set(filter_kb_ids_by_context(list(kb_meta.keys()), kb_meta, ctx))
            for ws_id in workspaces_seen:
                ws_kb_ids = [
                    r[0]
                    for r in (
                        await db.execute(_select(_KB.id).where(_KB.workspace_id == ws_id, _KB.is_archived.is_(False)))
                    ).all()
                ]
                ws_kb_ids = [i for i in ws_kb_ids if i in allowed_kb_ids]
                if not ws_kb_ids:
                    continue
                hits = await _retrieve(
                    db, workspace_id=ws_id, knowledge_base_ids=ws_kb_ids,
                    query=message, method="bm25", top_k=4,
                )
                for hit in hits:
                    if hit.chunk_id not in merged or hit.score > merged[hit.chunk_id].score:  # type: ignore[attr-defined]
                        merged[hit.chunk_id] = hit
            ranked = sorted(merged.values(), key=lambda r: -r.score)[:4]  # type: ignore[attr-defined]
            out: List[Source] = []
            for r in ranked:
                meta = kb_meta.get(r.knowledge_base_id, {})  # type: ignore[attr-defined]
                out.append(Source(
                    id=r.chunk_id, title=r.document_title or "Knowledge base document",  # type: ignore[attr-defined]
                    snippet=r.text[:240], url=(r.metadata or {}).get("url"),  # type: ignore[attr-defined]
                    score=round(float(r.score), 4),  # type: ignore[attr-defined]
                    trust_level=meta.get("trust_level"),
                    authority=meta.get("authority"),
                    region=meta.get("region"),
                    season=meta.get("season"),
                ))
            return out
        except Exception as exc:  # pragma: no cover - defensive fallback to legacy
            logger.debug("Workspace KB retrieval unavailable, using legacy corpus: %s", exc)
            return []

    async def respond(
        self,
        db,
        *,
        message: str,
        user_id_int: int,
        external_id: str,
        gps: Optional[Dict[str, float]] = None,
        history: Optional[List[Dict[str, str]]] = None,
        language: str = "bn",
    ) -> IntelligenceResult:
        # Language: a Bengali-script question means the farmer wants Bengali,
        # even if the UI header says English (the common default). The header
        # otherwise wins (explicit user language preference).
        import re as _re

        if _re.search(r"[\u0980-\u09FF]", message or ""):
            language = "bn"
        # 1. Context
        ctx: FarmerContext = await FarmerContextAssembler.assemble(
            db, user_id_int, external_id, gps
        )

        # 2. Retrieval (RAG) — workspace KBs when KB_RAG_ENABLED, else legacy corpus.
        sources: List[Source] = await self._retrieve_sources(db, message, user_id_int, ctx)
        if not sources:
            sources = self.retrieval.retrieve(message, k=4)

        # 3. Intent -> tools
        intent = classify_intent(message)
        tool_names = [t for t in intent["tools"] if t not in ("retrieval", "memory")]
        traces: List[ToolTrace] = []
        evidence: List[str] = []
        simulated = False
        for name in tool_names:
            trace = await run_tool(name, db, ctx, message, gps, external_id)
            traces.append(trace)
            if trace.provenance and trace.provenance.get("simulated"):
                simulated = True
            if trace.called and trace.result_summary:
                prov = ""
                if trace.provenance:
                    src = trace.provenance.get("source")
                    if src:
                        prov = f" [source: {src}]"
                evidence.append(f"- {name}: {trace.result_summary}{prov}")
            elif trace.error:
                evidence.append(f"- {name}: unavailable ({trace.error})")

        # Evidence quality gates generation: a nonsense/empty retrieval must
        # produce an honest "insufficient evidence" reply, not fluent advice.
        evidence_quality = assess_evidence(sources, traces)

        # 4. Synthesize — prefer the user's workspace chat model (Studio
        # provider connection, e.g. Groq) so connecting a provider in the
        # Studio also powers the farmer experience; fall back to the
        # env-configured legacy LLM when no workspace model is configured.
        prompt = self._build_prompt(message, ctx, sources, evidence, history, language, evidence_quality)
        ws_result = await self._synthesize_with_workspace_llm(db, user_id_int, prompt, language)
        if ws_result:
            answer = ws_result["text"]
        else:
            answer = self._synthesize(prompt, language)
        # Deterministic safety layer: chemical advice always carries handling
        # and verification notes, whatever the model produced.
        answer = guard_advice(answer, language)

        # Observability parity: farmer chats served by a workspace model are
        # traced like playground chats (stage timing + provider-reported tokens).
        if ws_result:
            try:
                from app.models.platform_models import AITrace

                db.add(AITrace(
                    workspace_id=ws_result["workspace_id"],
                    user_id=user_id_int,
                    operation="farmer_chat",
                    provider_type=ws_result.get("provider_type"),
                    model_id=ws_result.get("model_id"),
                    knowledge_base_ids=[],
                    query=message[:2000],
                    stages=[{"name": "llm_generation", "duration_ms": ws_result.get("latency_ms"), "status": "ok", "detail": f"model={ws_result.get('model_id')}"}],
                    retrieved=[{"chunk_id": s.id, "document_title": s.title, "score": s.score, "snippet": s.snippet} for s in sources],
                    token_usage=ws_result.get("token_usage"),
                    latency_ms=ws_result.get("latency_ms"),
                    status="ok",
                ))
                await db.commit()
            except Exception as trace_exc:  # tracing must never break the reply
                logger.debug("Farmer chat trace write failed: %s", trace_exc)
                try:
                    await db.rollback()
                except Exception:
                    pass

        # 5. Confidence + provenance (capped by the evidence actually retrieved)
        confidence = cap_confidence(self._confidence(ctx, traces, simulated), evidence_quality)
        result = IntelligenceResult(
            answer=answer,
            sources=sources,
            tool_traces=traces,
            context_used=ctx.to_dict(),
            confidence=round(confidence, 2),
            simulated_data_used=simulated,
            language=language,
            evidence_quality=evidence_quality,
        )
        return result

    # ------------------------------------------------------------------
    @staticmethod
    async def _synthesize_with_workspace_llm(db, user_id_int: int, prompt: str, language: str) -> dict | None:
        """Generate with the user's default workspace chat model, if any.

        Returns {text, token_usage, provider_type, model_id, latency_ms,
        workspace_id} or None (caller falls back to the env LLM) when the user
        has no workspace chat model configured or the call fails.
        """
        try:
            from sqlalchemy import select as _select

            from app.core.platform_deps import ensure_default_workspace
            from app.models.db_models import User as _User
            from app.rag.resolver import default_model, resolve_adapter

            user_row = (await db.execute(_select(_User).where(_User.id == user_id_int))).scalars().first()
            if user_row is None:
                return None
            ws = await ensure_default_workspace(db, user_row)
            chat_cfg = await default_model(db, ws.id, "chat")
            if chat_cfg is None:
                return None
            adapter, model_id = await resolve_adapter(db, ws.id, chat_cfg)
            from app.core.prompts import REASONING_CHAT_INSTRUCTION

            sys_inst = REASONING_CHAT_INSTRUCTION + (
                "\n\nRespond in Bengali (Bangla) unless the user writes in English."
                if language in ("bn", "bengali", "bn-BD")
                else "\n\nRespond in English."
            )
            result = await adapter.chat(
                [{"role": "system", "content": sys_inst}, {"role": "user", "content": prompt}],
                model_id,
                temperature=chat_cfg.temperature,
                max_tokens=chat_cfg.max_output_tokens or 1024,
            )
            text = (result.text or "").strip()
            if not text:
                return None
            return {
                "text": text,
                "token_usage": result.token_usage,
                "provider_type": adapter.provider_type,
                "model_id": model_id,
                "latency_ms": result.latency_ms,
                "workspace_id": ws.id,
            }
        except Exception as exc:  # fall back to env LLM on any failure
            logger.debug("Workspace LLM synthesis unavailable, using env LLM fallback: %s", exc)
            return None

    @staticmethod
    def _build_prompt(message, ctx, sources, evidence, history, language, evidence_quality=None) -> str:
        lang_name = "Bengali (Bangla)" if language in ("bn", "bengali", "bn-BD") else "English"
        lines = [f"USER QUESTION: {message}", "", f"LANGUAGE TO REPLY IN: {lang_name}", ""]

        if ctx.formatted:
            lines += ["FARMER CONTEXT:", ctx.formatted, ""]

        if sources:
            lines.append("RETRIEVED KNOWLEDGE (cite with [n]):")
            for i, s in enumerate(sources, 1):
                lines.append(f"[{i}] {s.title}: {s.snippet}")
            lines.append("")

        if evidence:
            lines.append("LIVE DATA FROM FARM TOOLS:")
            lines.extend(evidence)
            lines.append("")

        if history:
            recent = history[-4:]
            lines.append("CONVERSATION HISTORY:")
            for m in recent:
                role = m.get("role", "user")
                lines.append(f"- {role}: {m.get('content', '')}")
            lines.append("")

        lines += [
            "INSTRUCTIONS:",
            "- Give a practical, localized answer grounded in the farmer context and data above.",
            "- Cite retrieved knowledge with [n] where you use it.",
            "- If live data is limited or simulated, state that briefly and advise verifying with the local DAE office.",
            "- Be concise, actionable, and friendly. Reply in the requested language.",
            "- Distinguish verified source information from your own interpretation; never invent doses, prices, or dates.",
        ]
        if evidence_quality and evidence_quality.get("should_abstain"):
            lines += [
                "",
                f"EVIDENCE WARNING: retrieval quality is '{evidence_quality.get('level')}' "
                f"(reasons: {'; '.join(evidence_quality.get('reasons') or [])}).",
                "- You must NOT invent agricultural advice. Clearly tell the farmer (in the reply language) "
                "that the available knowledge sources do not contain reliable evidence for this question.",
                "- Suggest contacting the local DAE office or an agricultural expert, and ask at most the "
                "clarifying details that would matter (crop, location/district, season, symptoms).",
            ]
        elif evidence_quality and evidence_quality.get("level") == "weak":
            lines += [
                "",
                "EVIDENCE WARNING: retrieval quality is 'weak'. Treat any answer as provisional, "
                "state the uncertainty plainly, and advise verifying with the local DAE office.",
            ]
        return "\n".join(lines)

    @staticmethod
    def _synthesize(prompt: str, language: str) -> str:
        try:
            from app.core.prompts import REASONING_CHAT_INSTRUCTION
            from app.services.llm import call_llm

            sys_inst = REASONING_CHAT_INSTRUCTION + (
                "\n\nRespond in Bengali (Bangla) unless the user writes in English."
                if language in ("bn", "bengali", "bn-BD")
                else "\n\nRespond in English."
            )
            return call_llm(prompt, sys_inst).strip()
        except Exception as e:  # pragma: no cover - defensive
            logger.error("Synthesis LLM failed", error=str(e))
            return (
                "I'm operating in basic mode right now and couldn't generate a full answer. "
                "Please try again, or contact your local agricultural extension office (DAE)."
            )

    @staticmethod
    def _confidence(ctx, traces, simulated) -> float:
        score = 0.6
        if ctx.formatted:
            score += 0.1
        success = sum(1 for t in traces if t.called)
        score += min(0.15, 0.05 * success)
        if simulated:
            score = min(score, 0.7)
        return max(0.4, min(0.95, score))
