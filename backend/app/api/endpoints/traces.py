"""Observability: AI trace explorer, usage analytics, retention purge."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.platform_deps import write_audit
from app.db import get_db
from app.models.platform_models import (
    AITrace,
    AuditLog,
    Document,
    DocumentChunk,
    IngestionJob,
    KnowledgeBase,
    ModelConfiguration,
    PlaygroundConversation,
    ProviderConnection,
)

from .platform_common import page_meta, paginate_params, resolve_workspace

router = APIRouter()


def serialize_trace(t) -> dict:
    return {
        "id": t.id, "workspace_id": t.workspace_id, "user_id": t.user_id,
        "conversation_id": t.conversation_id, "agent_id": t.agent_id,
        "operation": t.operation, "provider_type": t.provider_type, "model_id": t.model_id,
        "knowledge_base_ids": t.knowledge_base_ids or [], "query": t.query,
        "stages": t.stages or [], "retrieved": t.retrieved, "token_usage": t.token_usage,
        "latency_ms": t.latency_ms, "status": t.status, "error": t.error,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


class PurgeRequest(BaseModel):
    older_than_days: int = 90


@router.get("/traces")
async def list_traces(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db),
                      operation: str | None = Query(default=None), status: str | None = Query(default=None),
                      conversation_id: str | None = Query(default=None), agent_id: str | None = Query(default=None),
                      q: str | None = Query(default=None), page: int = 1, page_size: int = 50):
    ws, _, _ = ws_role
    page, page_size = paginate_params(page, page_size)
    stmt = select(AITrace).where(AITrace.workspace_id == ws.id)
    if operation:
        stmt = stmt.where(AITrace.operation == operation)
    if status:
        stmt = stmt.where(AITrace.status == status)
    if conversation_id:
        stmt = stmt.where(AITrace.conversation_id == conversation_id)
    if agent_id:
        stmt = stmt.where(AITrace.agent_id == agent_id)
    if q:
        stmt = stmt.where(AITrace.query.ilike(f"%{q}%"))
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(AITrace.created_at.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return {"traces": [serialize_trace(t) for t in rows], **page_meta(int(total), page, page_size)}


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    t = (await db.execute(select(AITrace).where(AITrace.id == trace_id, AITrace.workspace_id == ws.id))).scalars().first()
    if t is None:
        raise HTTPException(status_code=404, detail="Trace not found")
    return serialize_trace(t)


@router.post("/traces/purge")
async def purge_traces(body: PurgeRequest, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    days = max(1, min(body.older_than_days, 3650))
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(delete(AITrace).where(AITrace.workspace_id == ws.id, AITrace.created_at < cutoff))
    deleted = int(result.rowcount or 0)
    await write_audit(db, workspace_id=ws.id, actor_user_id=user.id, action="trace.purge", detail={"older_than_days": days, "deleted": deleted})
    await db.commit()
    return {"deleted": deleted, "older_than_days": days}


@router.get("/analytics/overview")
async def analytics_overview(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role

    async def _count(model, *conds):
        stmt = select(func.count(model.id)).where(model.workspace_id == ws.id, *conds)  # type: ignore[attr-defined]
        return int((await db.execute(stmt)).scalar() or 0)

    providers = await _count(ProviderConnection)
    models = await _count(ModelConfiguration)
    kbs = await _count(KnowledgeBase)
    docs = await _count(Document)
    chunks = await _count(DocumentChunk)
    conversations = await _count(PlaygroundConversation)
    traces = await _count(AITrace)
    failed_traces = await _count(AITrace, AITrace.status == "failed")
    failed_jobs = await _count(IngestionJob, IngestionJob.status == "failed")
    pending_jobs = await _count(IngestionJob, IngestionJob.status == "pending")

    # Token totals include ONLY traces where the provider reported usage.
    token_rows = (await db.execute(select(AITrace.token_usage).where(AITrace.workspace_id == ws.id, AITrace.token_usage.isnot(None)))).scalars().all()
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reported_traces": 0}
    for usage in token_rows:
        if not isinstance(usage, dict):
            continue
        totals["reported_traces"] += 1
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            if isinstance(usage.get(key), (int, float)):
                totals[key] += int(usage[key])

    by_operation_rows = (await db.execute(
        select(AITrace.operation, func.count(AITrace.id)).where(AITrace.workspace_id == ws.id).group_by(AITrace.operation)
    )).all()
    by_model_rows = (await db.execute(
        select(AITrace.model_id, func.count(AITrace.id), func.avg(AITrace.latency_ms))
        .where(AITrace.workspace_id == ws.id, AITrace.model_id.isnot(None))
        .group_by(AITrace.model_id)
    )).all()
    recent_failures = (await db.execute(
        select(AITrace).where(AITrace.workspace_id == ws.id, AITrace.status == "failed").order_by(AITrace.created_at.desc()).limit(5)
    )).scalars().all()
    audit_recent = (await db.execute(
        select(AuditLog).where(AuditLog.workspace_id == ws.id).order_by(AuditLog.created_at.desc()).limit(10)
    )).scalars().all()

    return {
        "workspace_id": ws.id,
        "counts": {
            "providers": providers, "models": models, "knowledge_bases": kbs,
            "documents": docs, "chunks": chunks, "conversations": conversations,
            "traces": traces, "failed_traces": failed_traces,
            "failed_jobs": failed_jobs, "pending_jobs": pending_jobs,
        },
        "token_usage_reported": totals,
        "traces_by_operation": {op: int(c) for op, c in by_operation_rows},
        "traces_by_model": [
            {"model_id": mid, "count": int(c), "avg_latency_ms": round(float(avg), 2) if avg is not None else None}
            for mid, c, avg in by_model_rows
        ],
        "recent_failed_traces": [serialize_trace(t) for t in recent_failures],
        "recent_audit_events": [
            {"id": a.id, "action": a.action, "resource_type": a.resource_type, "resource_id": a.resource_id,
             "detail": a.detail, "created_at": a.created_at.isoformat() if a.created_at else None}
            for a in audit_recent
        ],
        "notes": "Token totals cover only traces whose provider reported usage; unreported traces contribute 0 rather than estimates.",
    }
