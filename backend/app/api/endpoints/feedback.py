"""Farmer feedback on assistant answers.

Closes the knowledge loop: the farmer rates an answer, the rating is stored
with the question, the answer and the cited sources, and studio curators can
list open items and mark them resolved after fixing the corpus.

Nothing here is synthesized: the stored text is exactly what the farmer saw.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.platform_deps import ensure_default_workspace
from app.db import get_db
from app.models.db_models import User
from app.models.platform_models import FarmerFeedback

from .platform_common import page_meta, paginate_params, resolve_workspace

router = APIRouter()

RATINGS = ("up", "down")
REASONS = ("wrong", "unsafe", "unclear", "not_local", "helpful", "other")
STATUSES = ("open", "resolved")


class FeedbackCreate(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    answer: str | None = Field(default=None, max_length=20000)
    rating: str
    reason: str | None = None
    comment: str | None = Field(default=None, max_length=2000)
    sources: list[dict] | None = None
    conversation_id: int | None = None


class FeedbackUpdate(BaseModel):
    status: str


@router.post("/feedback", status_code=201)
async def create_feedback(
    body: FeedbackCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.rating not in RATINGS:
        raise HTTPException(status_code=400, detail=f"rating must be one of {', '.join(RATINGS)}")
    if body.reason is not None and body.reason not in REASONS:
        raise HTTPException(status_code=400, detail=f"reason must be one of {', '.join(REASONS)}")
    ws = await ensure_default_workspace(db, current_user)
    row = FarmerFeedback(
        workspace_id=ws.id,
        user_id=current_user.id,
        conversation_id=body.conversation_id,
        query=body.query,
        answer=body.answer,
        rating=body.rating,
        reason=body.reason,
        comment=body.comment,
        sources=body.sources or [],
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "rating": row.rating, "status": row.status}


@router.get("/feedback")
async def list_feedback(
    ws_role=Depends(resolve_workspace),
    db: AsyncSession = Depends(get_db),
    rating: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = 1,
    page_size: int = 50,
):
    ws, _, _ = ws_role
    page, page_size = paginate_params(page, page_size)
    stmt = select(FarmerFeedback).where(FarmerFeedback.workspace_id == ws.id)
    if rating:
        stmt = stmt.where(FarmerFeedback.rating == rating)
    if status:
        stmt = stmt.where(FarmerFeedback.status == status)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (
        await db.execute(
            stmt.order_by(FarmerFeedback.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    items = [
        {
            "id": r.id,
            "user_id": r.user_id,
            "conversation_id": r.conversation_id,
            "query": r.query,
            "answer": r.answer,
            "rating": r.rating,
            "reason": r.reason,
            "comment": r.comment,
            "sources": r.sources or [],
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
        }
        for r in rows
    ]
    return {"feedback": items, **page_meta(int(total), page, page_size)}


@router.patch("/feedback/{feedback_id}")
async def update_feedback(
    feedback_id: str,
    body: FeedbackUpdate,
    ws_role=Depends(resolve_workspace),
    db: AsyncSession = Depends(get_db),
):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    if body.status not in STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of {', '.join(STATUSES)}")
    row = (
        await db.execute(
            select(FarmerFeedback).where(
                FarmerFeedback.id == feedback_id, FarmerFeedback.workspace_id == ws.id
            )
        )
    ).scalars().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Feedback not found")
    row.status = body.status
    row.resolved_at = datetime.now(timezone.utc) if body.status == "resolved" else None
    await db.commit()
    return {"id": row.id, "status": row.status}
