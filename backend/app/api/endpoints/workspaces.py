"""Workspace + membership management (owner-scoped)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.platform_deps import ROLE_ORDER, list_my_workspaces, workspace_role, write_audit
from app.db import get_db
from app.models.db_models import User
from app.models.platform_models import (
    Agent,
    AITrace,
    Document,
    DocumentChunk,
    DocumentVersion,
    EvaluationDataset,
    EvaluationItem,
    EvaluationRun,
    IngestionJob,
    KnowledgeBase,
    ModelConfiguration,
    PlaygroundConversation,
    PlaygroundMessage,
    ProviderConnection,
    RAGConfiguration,
    AuditLog,
    Workflow,
    WorkflowExecution,
    Workspace,
    WorkspaceMember,
)

from .platform_common import serialize_workspace

router = APIRouter()


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)


class WorkspaceUpdate(BaseModel):
    name: str | None = None
    settings: dict | None = None


class MemberCreate(BaseModel):
    username: str = Field(..., min_length=1)
    role: str = Field(default="editor")


class MemberUpdate(BaseModel):
    role: str


@router.get("")
async def list_workspaces(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = await list_my_workspaces(db, user)
    return {"workspaces": [serialize_workspace(ws, role) for ws, role in rows]}


@router.post("", status_code=201)
async def create_workspace(body: WorkspaceCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ws = Workspace(name=body.name.strip(), owner_id=user.id, settings={})
    db.add(ws)
    await db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    await write_audit(db, workspace_id=ws.id, actor_user_id=user.id, action="workspace.create", resource_type="workspace", resource_id=ws.id)
    await db.commit()
    await db.refresh(ws)
    return serialize_workspace(ws, "owner")


async def _get_ws_for_member(db, user, workspace_id, min_role="viewer"):
    role = await workspace_role(db, workspace_id, user.id)
    ws = (await db.execute(select(Workspace).where(Workspace.id == workspace_id))).scalars().first() if role else None
    if ws is None or role is None or ROLE_ORDER.get(role, 0) < ROLE_ORDER.get(min_role, 1):
        raise HTTPException(status_code=404, detail="Workspace not found")
    return ws, role


@router.get("/{workspace_id}")
async def get_workspace_ep(workspace_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ws, role = await _get_ws_for_member(db, user, workspace_id)
    return serialize_workspace(ws, role)


@router.patch("/{workspace_id}")
async def update_workspace(workspace_id: str, body: WorkspaceUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ws, _ = await _get_ws_for_member(db, user, workspace_id, min_role="editor")
    if body.name is not None:
        ws.name = body.name.strip() or ws.name
    if body.settings is not None:
        merged = dict(ws.settings or {})
        merged.update(body.settings)
        ws.settings = merged
    await write_audit(db, workspace_id=ws.id, actor_user_id=user.id, action="workspace.update", resource_type="workspace", resource_id=ws.id)
    await db.commit()
    await db.refresh(ws)
    return serialize_workspace(ws, "editor")


@router.delete("/{workspace_id}")
async def delete_workspace(workspace_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ws, role = await _get_ws_for_member(db, user, workspace_id, min_role="owner")
    # Delete dependent platform rows (in FK-safe order), then memberships/workspace.
    for model in (DocumentChunk, DocumentVersion, Document, IngestionJob, PlaygroundMessage,
                  PlaygroundConversation, AITrace, EvaluationRun, EvaluationItem, EvaluationDataset,
                  Agent, RAGConfiguration, KnowledgeBase, ModelConfiguration, ProviderConnection,
                  WorkflowExecution, Workflow, AuditLog):
        await db.execute(delete(model).where(model.workspace_id == workspace_id))  # type: ignore[attr-defined]
    await db.execute(delete(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id))
    await db.delete(ws)
    await db.commit()
    return {"deleted": True, "workspace_id": workspace_id}


@router.get("/{workspace_id}/members")
async def list_members(workspace_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_ws_for_member(db, user, workspace_id)
    rows = (
        await db.execute(
            select(WorkspaceMember, User)
            .join(User, User.id == WorkspaceMember.user_id)
            .where(WorkspaceMember.workspace_id == workspace_id)
            .order_by(WorkspaceMember.id.asc())
        )
    ).all()
    return {
        "members": [
            {"id": m.id, "workspace_id": m.workspace_id, "user_id": m.user_id, "username": u.username,
             "role": m.role, "created_at": m.created_at.isoformat() if m.created_at else None}
            for m, u in rows
        ]
    }


@router.post("/{workspace_id}/members", status_code=201)
async def add_member(workspace_id: str, body: MemberCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_ws_for_member(db, user, workspace_id, min_role="owner")
    if body.role not in ("editor", "viewer"):
        raise HTTPException(status_code=400, detail="Role must be editor or viewer (ownership is not transferable here)")
    target = (await db.execute(select(User).where(User.username == body.username))).scalars().first()
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    existing = await workspace_role(db, workspace_id, target.id)
    if existing is not None:
        raise HTTPException(status_code=409, detail="User is already a workspace member")
    member = WorkspaceMember(workspace_id=workspace_id, user_id=target.id, role=body.role)
    db.add(member)
    await write_audit(db, workspace_id=workspace_id, actor_user_id=user.id, action="workspace.member.add",
                      resource_type="user", resource_id=str(target.id), detail={"role": body.role})
    await db.commit()
    await db.refresh(member)
    return {"id": member.id, "workspace_id": workspace_id, "user_id": target.id, "username": target.username, "role": member.role}


@router.patch("/{workspace_id}/members/{member_id}")
async def update_member(workspace_id: str, member_id: int, body: MemberUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_ws_for_member(db, user, workspace_id, min_role="owner")
    if body.role not in ("editor", "viewer", "owner"):
        raise HTTPException(status_code=400, detail="Invalid role")
    member = (await db.execute(select(WorkspaceMember).where(WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == workspace_id))).scalars().first()
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found")
    if member.role == "owner" and body.role != "owner":
        owners = (await db.execute(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.role == "owner"))).scalars().all()
        if len(owners) <= 1:
            raise HTTPException(status_code=400, detail="Cannot demote the last owner")
    member.role = body.role
    await db.commit()
    await db.refresh(member)
    return {"id": member.id, "user_id": member.user_id, "role": member.role}


@router.delete("/{workspace_id}/members/{member_id}")
async def remove_member(workspace_id: str, member_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_ws_for_member(db, user, workspace_id, min_role="owner")
    member = (await db.execute(select(WorkspaceMember).where(WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == workspace_id))).scalars().first()
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found")
    if member.user_id == user.id:
        raise HTTPException(status_code=400, detail="You cannot remove yourself; transfer/delete the workspace instead")
    if member.role == "owner":
        raise HTTPException(status_code=400, detail="Cannot remove an owner via this endpoint")
    await db.execute(delete(WorkspaceMember).where(WorkspaceMember.id == member_id))
    await db.commit()
    return {"removed": True}
