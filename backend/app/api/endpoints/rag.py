"""RAG configurations, retrieval explorer, AI playground + model comparison."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.platform_deps import write_audit
from app.core.rate_limit import limiter
from app.db import get_db
from app.models.platform_models import (
    Agent,
    AITrace,
    KnowledgeBase,
    ModelConfiguration,
    PlaygroundConversation,
    PlaygroundMessage,
    RAGConfiguration,
)
from app.providers.base import ProviderError
from app.rag.resolver import default_model, get_model_config, resolve_adapter
from app.rag.retrieval import retrieve_chunks
from app.services.playground_service import ChatExecutionError, execute_chat, persist_chat_turn

from .platform_common import page_meta, paginate_params, resolve_workspace, serialize_rag_config

router = APIRouter()

RETRIEVAL_METHODS = ("dense", "bm25", "hybrid", "keyword")


class RAGConfigCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    knowledge_base_ids: list[str] | None = None
    chat_model_config_id: str | None = None
    embedding_model_config_id: str | None = None
    reranker_model_config_id: str | None = None
    retrieval_method: str = "hybrid"
    top_k: int = 5
    similarity_threshold: float | None = None
    system_prompt: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    query_rewriting: bool = False
    enabled: bool = True


class RAGConfigUpdate(BaseModel):
    name: str | None = None
    knowledge_base_ids: list[str] | None = None
    chat_model_config_id: str | None = None
    embedding_model_config_id: str | None = None
    reranker_model_config_id: str | None = None
    retrieval_method: str | None = None
    top_k: int | None = None
    similarity_threshold: float | None = None
    system_prompt: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    query_rewriting: bool | None = None
    enabled: bool | None = None


class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1)
    knowledge_base_ids: list[str] | None = None
    rag_config_id: str | None = None
    method: str | None = None
    top_k: int | None = None
    similarity_threshold: float | None = None
    metadata_filter: dict | None = None
    query_rewriting: bool = False


class ConversationCreate(BaseModel):
    title: str | None = None
    rag_config_id: str | None = None
    agent_id: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    rag_config_id: str | None = None
    agent_id: str | None = None
    model_config_id: str | None = None
    knowledge_base_ids: list[str] | None = None


class CompareRequest(BaseModel):
    message: str = Field(..., min_length=1)
    model_config_ids: list[str] = Field(..., min_length=1, max_length=5)
    rag_config_id: str | None = None
    agent_id: str | None = None
    knowledge_base_ids: list[str] | None = None


async def _get_rag_cfg(db, workspace_id, cfg_id):
    if not cfg_id:
        return None
    cfg = (await db.execute(select(RAGConfiguration).where(RAGConfiguration.id == cfg_id, RAGConfiguration.workspace_id == workspace_id))).scalars().first()
    if cfg is None:
        raise HTTPException(status_code=404, detail="RAG configuration not found")
    return cfg


async def _get_agent(db, workspace_id, agent_id):
    if not agent_id:
        return None
    agent = (await db.execute(select(Agent).where(Agent.id == agent_id, Agent.workspace_id == workspace_id))).scalars().first()
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


async def _validate_kb_ids(db, workspace_id, kb_ids):
    for kb_id in kb_ids or []:
        kb = (await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.workspace_id == workspace_id))).scalars().first()
        if kb is None:
            raise HTTPException(status_code=404, detail="Knowledge base not found in this workspace")


async def _validate_model_role(db, workspace_id, model_id, expected_role):
    if not model_id:
        return None
    m = await get_model_config(db, workspace_id, model_id)
    if m is None:
        raise HTTPException(status_code=404, detail="Model not found in this workspace")
    if expected_role == "chat":
        ok = m.role in ("chat", "vision")
    elif expected_role:
        ok = m.role == expected_role
    else:
        ok = True
    if not ok:
        raise HTTPException(status_code=400, detail=f"Model '{m.display_name}' has role '{m.role}'; expected {expected_role}")
    return m


# --- RAG configurations -----------------------------------------------------------

@router.post("/rag-configurations", status_code=201)
async def create_rag_config(body: RAGConfigCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    if body.retrieval_method not in RETRIEVAL_METHODS:
        raise HTTPException(status_code=400, detail=f"Invalid retrieval_method. Supported: {', '.join(RETRIEVAL_METHODS)}")
    await _validate_kb_ids(db, ws.id, body.knowledge_base_ids)
    await _validate_model_role(db, ws.id, body.chat_model_config_id, "chat")
    await _validate_model_role(db, ws.id, body.embedding_model_config_id, "embedding")
    await _validate_model_role(db, ws.id, body.reranker_model_config_id, "rerank")
    cfg = RAGConfiguration(
        workspace_id=ws.id, name=body.name.strip(), knowledge_base_ids=body.knowledge_base_ids or [],
        chat_model_config_id=body.chat_model_config_id, embedding_model_config_id=body.embedding_model_config_id,
        reranker_model_config_id=body.reranker_model_config_id,
        retrieval_method=body.retrieval_method, top_k=max(1, min(body.top_k or 5, 50)),
        similarity_threshold=body.similarity_threshold, system_prompt=body.system_prompt,
        temperature=body.temperature if body.temperature is not None else 0.2,
        max_tokens=body.max_tokens or 1024, query_rewriting=body.query_rewriting, enabled=body.enabled,
    )
    db.add(cfg)
    await db.commit()
    await db.refresh(cfg)
    return serialize_rag_config(cfg)


@router.get("/rag-configurations")
async def list_rag_configs(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    rows = (await db.execute(select(RAGConfiguration).where(RAGConfiguration.workspace_id == ws.id).order_by(RAGConfiguration.created_at.desc()))).scalars().all()
    return {"rag_configurations": [serialize_rag_config(c) for c in rows]}


@router.get("/rag-configurations/{cfg_id}")
async def get_rag_config(cfg_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    return serialize_rag_config(await _get_rag_cfg(db, ws.id, cfg_id))


@router.patch("/rag-configurations/{cfg_id}")
async def update_rag_config(cfg_id: str, body: RAGConfigUpdate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    cfg = await _get_rag_cfg(db, ws.id, cfg_id)
    data = body.model_dump(exclude_unset=True)
    if "retrieval_method" in data and data["retrieval_method"] not in RETRIEVAL_METHODS:
        raise HTTPException(status_code=400, detail=f"Invalid retrieval_method. Supported: {', '.join(RETRIEVAL_METHODS)}")
    if "knowledge_base_ids" in data and data["knowledge_base_ids"] is not None:
        await _validate_kb_ids(db, ws.id, data["knowledge_base_ids"])
    for key, value in data.items():
        setattr(cfg, key, value)
    await db.commit()
    await db.refresh(cfg)
    return serialize_rag_config(cfg)


@router.delete("/rag-configurations/{cfg_id}")
async def delete_rag_config(cfg_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    cfg = await _get_rag_cfg(db, ws.id, cfg_id)
    await db.delete(cfg)
    await db.commit()
    return {"deleted": True}


# --- Retrieval explorer -------------------------------------------------------------

@router.post("/rag/retrieve")
async def retrieve_explorer(body: RetrieveRequest, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    cfg = await _get_rag_cfg(db, ws.id, body.rag_config_id) if body.rag_config_id else None
    kb_ids = body.knowledge_base_ids
    method = body.method or (cfg.retrieval_method if cfg else "hybrid")
    top_k = body.top_k or (cfg.top_k if cfg else 5)
    threshold = body.similarity_threshold if body.similarity_threshold is not None else (cfg.similarity_threshold if cfg else None)
    do_rewrite = body.query_rewriting or (bool(cfg.query_rewriting) if cfg else False)
    chat_cfg_id = cfg.chat_model_config_id if cfg else None
    if not kb_ids:
        kb_ids = list(cfg.knowledge_base_ids or []) if cfg else []
    if not kb_ids:
        rows = (await db.execute(select(KnowledgeBase.id).where(KnowledgeBase.workspace_id == ws.id, KnowledgeBase.is_archived.is_(False)))).all()
        kb_ids = [r[0] for r in rows]
    await _validate_kb_ids(db, ws.id, kb_ids)
    if method not in RETRIEVAL_METHODS:
        raise HTTPException(status_code=400, detail=f"Invalid method. Supported: {', '.join(RETRIEVAL_METHODS)}")

    # Embedding model: config -> KB default -> workspace default embedding model.
    emb_cfg = None
    if cfg is not None and cfg.embedding_model_config_id:
        emb_cfg = await get_model_config(db, ws.id, cfg.embedding_model_config_id)
    if emb_cfg is None:
        for kb_id in kb_ids:
            kb = (await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.workspace_id == ws.id))).scalars().first()
            if kb is not None and kb.embedding_model_config_id:
                emb_cfg = await get_model_config(db, ws.id, kb.embedding_model_config_id)
                if emb_cfg is not None:
                    break
    if emb_cfg is None:
        emb_cfg = await default_model(db, ws.id, "embedding")

    stages: list[dict] = []
    queries = [body.query]
    rewrites: list[str] = []
    chat_cfg = await get_model_config(db, ws.id, chat_cfg_id) if chat_cfg_id else None
    if chat_cfg is None:
        chat_cfg = await default_model(db, ws.id, "chat")
    if do_rewrite and chat_cfg is not None:
        start = time.perf_counter()
        try:
            adapter, model_id = await resolve_adapter(db, ws.id, chat_cfg)
            result = await adapter.chat(
                [{"role": "system", "content": "Rewrite the question into a concise search query. Output only the rewritten query."},
                 {"role": "user", "content": body.query}],
                model_id, temperature=0.0, max_tokens=256,
            )
            rewritten = (result.text or "").strip()
            if rewritten and rewritten != body.query:
                queries.append(rewritten)
                rewrites.append(rewritten)
            stages.append({"name": "query_rewriting", "duration_ms": round((time.perf_counter() - start) * 1000, 2), "status": "ok", "detail": f"model={model_id}"})
        except Exception as exc:
            stages.append({"name": "query_rewriting", "duration_ms": round((time.perf_counter() - start) * 1000, 2), "status": "failed", "detail": str(getattr(exc, "message", exc))[:300]})
    elif do_rewrite:
        stages.append({"name": "query_rewriting", "duration_ms": 0.0, "status": "skipped", "detail": "No chat model configured for rewriting"})

    merged: dict[str, object] = {}
    effective_method = method
    for q in queries:
        emb_vector = None
        emb_stage = None
        if emb_cfg is not None and method in ("dense", "hybrid"):
            estart = time.perf_counter()
            try:
                adapter, model_id = await resolve_adapter(db, ws.id, emb_cfg)
                eres = await adapter.embed([q], model_id)
                emb_vector = eres.vectors[0] if eres.vectors else None
                emb_stage = {"name": "embedding", "duration_ms": round((time.perf_counter() - estart) * 1000, 2), "status": "ok", "detail": f"model={model_id} dim={eres.dim}"}
            except Exception as exc:
                emb_stage = {"name": "embedding", "duration_ms": round((time.perf_counter() - estart) * 1000, 2), "status": "failed", "detail": str(getattr(exc, "message", exc))[:300]}
                if method == "dense":
                    effective_method = "bm25"
        if emb_stage and q == body.query:
            stages.append(emb_stage)
        try:
            found = await retrieve_chunks(
                db, workspace_id=ws.id, knowledge_base_ids=list(kb_ids), query=q,
                method=effective_method, top_k=top_k, similarity_threshold=threshold,
                query_embedding=emb_vector, metadata_filter=body.metadata_filter,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        for item in found:
            existing = merged.get(item.chunk_id)
            if existing is None or item.score > existing.score:  # type: ignore[attr-defined]
                merged[item.chunk_id] = item
    retrieved = sorted(merged.values(), key=lambda r: -r.score)[:top_k]

    reranked = False
    if cfg is not None and cfg.reranker_model_config_id and retrieved:
        reranker_cfg = await get_model_config(db, ws.id, cfg.reranker_model_config_id)
        if reranker_cfg is not None:
            try:
                adapter, model_id = await resolve_adapter(db, ws.id, reranker_cfg)
                scores = await adapter.rerank(body.query, [r.text for r in retrieved], model_id)
                for item, score in zip(retrieved, scores):
                    item.rerank_score = float(score)
                retrieved.sort(key=lambda r: -(r.rerank_score or 0.0))
                reranked = True
                stages.append({"name": "reranking", "duration_ms": 0.0, "status": "ok", "detail": f"model={model_id}"})
            except Exception as exc:
                stages.append({"name": "reranking", "duration_ms": 0.0, "status": "failed", "detail": str(getattr(exc, "message", exc))[:300] + " (original order kept)"})

    results = []
    for i, r in enumerate(retrieved, 1):
        citation = r.to_citation(i)
        citation["text"] = r.text
        results.append(citation)
    return {
        "query": body.query,
        "rewritten_queries": rewrites,
        "method": effective_method,
        "requested_method": method,
        "reranked": reranked,
        "knowledge_base_ids": list(kb_ids),
        "results": results,
        "stages": stages,
    }


# --- Playground conversations ---------------------------------------------------------

def _serialize_conversation(conv, messages=None):
    out = {
        "id": conv.id, "workspace_id": conv.workspace_id, "user_id": conv.user_id,
        "agent_id": conv.agent_id, "rag_config_id": conv.rag_config_id, "title": conv.title,
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }
    if messages is not None:
        out["messages"] = messages
    return out


def _serialize_message(m):
    return {
        "id": m.id, "conversation_id": m.conversation_id, "role": m.role, "content": m.content,
        "sources": m.sources, "trace_id": m.trace_id, "model_snapshot": m.model_snapshot,
        "token_usage": m.token_usage, "latency_ms": m.latency_ms,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


@router.post("/playground/conversations", status_code=201)
async def create_conversation(body: ConversationCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    await _get_rag_cfg(db, ws.id, body.rag_config_id)
    await _get_agent(db, ws.id, body.agent_id)
    conv = PlaygroundConversation(
        workspace_id=ws.id, user_id=user.id, agent_id=body.agent_id,
        rag_config_id=body.rag_config_id, title=body.title,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return _serialize_conversation(conv, [])


@router.get("/playground/conversations")
async def list_conversations(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db), page: int = 1, page_size: int = 50):
    ws, _, user = ws_role
    page, page_size = paginate_params(page, page_size)
    stmt = select(PlaygroundConversation).where(PlaygroundConversation.workspace_id == ws.id, PlaygroundConversation.user_id == user.id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(PlaygroundConversation.updated_at.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return {"conversations": [_serialize_conversation(c) for c in rows], **page_meta(int(total), page, page_size)}


async def _get_conversation(db, workspace_id, user_id, conv_id):
    conv = (await db.execute(select(PlaygroundConversation).where(PlaygroundConversation.id == conv_id, PlaygroundConversation.workspace_id == workspace_id, PlaygroundConversation.user_id == user_id))).scalars().first()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.get("/playground/conversations/{conv_id}")
async def get_conversation(conv_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, user = ws_role
    conv = await _get_conversation(db, ws.id, user.id, conv_id)
    msgs = (await db.execute(select(PlaygroundMessage).where(PlaygroundMessage.conversation_id == conv.id).order_by(PlaygroundMessage.created_at.asc()))).scalars().all()
    return _serialize_conversation(conv, [_serialize_message(m) for m in msgs])


@router.delete("/playground/conversations/{conv_id}")
async def delete_conversation(conv_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, user = ws_role
    conv = await _get_conversation(db, ws.id, user.id, conv_id)
    await db.execute(update(AITrace).where(AITrace.conversation_id == conv.id).values(conversation_id=None))
    await db.execute(delete(PlaygroundMessage).where(PlaygroundMessage.conversation_id == conv.id))
    await db.delete(conv)
    await db.commit()
    return {"deleted": True}


@router.post("/playground/conversations/{conv_id}/chat")
@limiter.limit("20/minute")
async def chat_in_conversation(request: Request, conv_id: str, body: ChatRequest, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    conv = await _get_conversation(db, ws.id, user.id, conv_id)
    rag_cfg = await _get_rag_cfg(db, ws.id, body.rag_config_id or conv.rag_config_id)
    agent = await _get_agent(db, ws.id, body.agent_id or conv.agent_id)
    chat_cfg = await get_model_config(db, ws.id, body.model_config_id) if body.model_config_id else None
    if body.model_config_id and chat_cfg is None:
        raise HTTPException(status_code=404, detail="Model not found in this workspace")
    if body.knowledge_base_ids:
        await _validate_kb_ids(db, ws.id, body.knowledge_base_ids)
        if rag_cfg is None:
            rag_cfg = RAGConfiguration(workspace_id=ws.id, name="(chat override)", knowledge_base_ids=body.knowledge_base_ids)
        else:
            rag_cfg = RAGConfiguration(
                workspace_id=ws.id, name=rag_cfg.name, knowledge_base_ids=body.knowledge_base_ids,
                chat_model_config_id=rag_cfg.chat_model_config_id, embedding_model_config_id=rag_cfg.embedding_model_config_id,
                reranker_model_config_id=rag_cfg.reranker_model_config_id, retrieval_method=rag_cfg.retrieval_method,
                top_k=rag_cfg.top_k, similarity_threshold=rag_cfg.similarity_threshold, system_prompt=rag_cfg.system_prompt,
                temperature=rag_cfg.temperature, max_tokens=rag_cfg.max_tokens, query_rewriting=rag_cfg.query_rewriting,
            )
    history_rows = (await db.execute(select(PlaygroundMessage).where(PlaygroundMessage.conversation_id == conv.id).order_by(PlaygroundMessage.created_at.desc()).limit(10))).scalars().all()
    history = [{"role": m.role, "content": m.content} for m in reversed(history_rows)]
    try:
        result = await execute_chat(
            db, workspace_id=ws.id, user_id=user.id, message=body.message,
            rag_cfg=rag_cfg, agent=agent, chat_model_cfg=chat_cfg, history=history,
            conversation_id=conv.id, operation="agent" if agent else "chat",
        )
    except ChatExecutionError as exc:
        # Keep the user's turn visible in history even when generation failed.
        db.add(PlaygroundMessage(workspace_id=ws.id, conversation_id=conv.id, role="user", content=body.message))
        if not conv.title:
            conv.title = body.message[:80]
        await db.commit()
        raise HTTPException(status_code=502, detail={"message": exc.message, "trace_id": exc.trace_id}) from None
    assistant_msg = await persist_chat_turn(db, workspace_id=ws.id, user_id=user.id, conversation=conv,
                                            user_message=body.message, result=result)
    return {
        "conversation_id": conv.id,
        "answer": result["answer"],
        "message_id": assistant_msg.id,
        "citations": result["citations"],
        "sources": result["citations"],
        "trace_id": result["trace_id"],
        "token_usage": result["token_usage"],
        "estimated_cost": result["estimated_cost"],
        "latency_ms": result["latency_ms"],
        "total_latency_ms": result["total_latency_ms"],
        "provider_type": result["provider_type"],
        "model_id": result["model_id"],
        "stages": result["stages"],
        "rewritten_queries": result.get("rewritten_queries", []),
    }


@router.post("/playground/compare")
@limiter.limit("10/minute")
async def compare_models(request: Request, body: CompareRequest, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    rag_cfg = await _get_rag_cfg(db, ws.id, body.rag_config_id)
    agent = await _get_agent(db, ws.id, body.agent_id)
    if body.knowledge_base_ids:
        await _validate_kb_ids(db, ws.id, body.knowledge_base_ids)
    results = []
    seen: set[str] = set()
    for model_config_id in body.model_config_ids:
        if model_config_id in seen:
            continue
        seen.add(model_config_id)
        model_cfg = await get_model_config(db, ws.id, model_config_id)
        if model_cfg is None:
            results.append({"model_config_id": model_config_id, "ok": False, "error": "Model not found in this workspace"})
            continue
        # KB override via a snapshot config copy
        effective_cfg = rag_cfg
        if body.knowledge_base_ids:
            effective_cfg = RAGConfiguration(
                workspace_id=ws.id, name="(compare override)", knowledge_base_ids=body.knowledge_base_ids,
                chat_model_config_id=model_config_id,
                embedding_model_config_id=rag_cfg.embedding_model_config_id if rag_cfg else None,
                reranker_model_config_id=rag_cfg.reranker_model_config_id if rag_cfg else None,
                retrieval_method=rag_cfg.retrieval_method if rag_cfg else "hybrid",
                top_k=rag_cfg.top_k if rag_cfg else 5,
                similarity_threshold=rag_cfg.similarity_threshold if rag_cfg else None,
                system_prompt=rag_cfg.system_prompt if rag_cfg else None,
                temperature=rag_cfg.temperature if rag_cfg else None,
                max_tokens=rag_cfg.max_tokens if rag_cfg else None,
                query_rewriting=rag_cfg.query_rewriting if rag_cfg else False,
            )
        try:
            out = await execute_chat(
                db, workspace_id=ws.id, user_id=user.id, message=body.message,
                rag_cfg=effective_cfg, agent=agent, chat_model_cfg=model_cfg, operation="compare",
            )
            results.append({
                "model_config_id": model_config_id, "ok": True,
                "display_name": model_cfg.display_name, "model_id": model_cfg.model_id,
                "provider_type": out["provider_type"],
                "answer": out["answer"], "citations": out["citations"],
                "trace_id": out["trace_id"], "token_usage": out["token_usage"],
                "estimated_cost": out["estimated_cost"],
                "latency_ms": out["latency_ms"], "total_latency_ms": out["total_latency_ms"],
                "stages": out["stages"],
            })
        except ChatExecutionError as exc:
            results.append({
                "model_config_id": model_config_id, "ok": False,
                "display_name": model_cfg.display_name, "model_id": model_cfg.model_id,
                "error": exc.message, "trace_id": exc.trace_id,
            })
        except Exception as exc:  # pragma: no cover - defensive per-model isolation
            results.append({"model_config_id": model_config_id, "ok": False, "error": f"{exc.__class__.__name__}: {exc}"[:500]})
    return {"results": results, "compared_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
