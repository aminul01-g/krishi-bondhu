"""Workspace tenancy helpers for platform routes.

Isolation rule: a resource outside the caller's workspace is indistinguishable
from a missing one (404, never 403 with details). Legacy users with no
workspace get a personal default workspace on first platform use.
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import User
from app.models.platform_models import AuditLog, Workspace, WorkspaceMember

ROLE_ORDER = {"viewer": 1, "editor": 2, "owner": 3}


async def workspace_role(db: AsyncSession, workspace_id: str, user_id: int) -> str | None:
    row = (
        await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == user_id,
            )
        )
    ).scalars().first()
    return row.role if row else None


async def ensure_default_workspace(db: AsyncSession, user: User) -> Workspace:
    """Return the user's first workspace, creating one exactly once.

    Concurrency: on Postgres the user row is locked for the duration of the
    check-and-create, so two simultaneous first requests cannot both create a
    workspace (previously a race produced two identical "My Workspace" rows,
    and the farmer chat could look in the empty one). Workspace and membership
    are written in ONE transaction so a crash cannot leave an orphan workspace.
    """
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    membership = (
        await db.execute(
            select(WorkspaceMember)
            .where(WorkspaceMember.user_id == user.id)
            .order_by(WorkspaceMember.id.asc())
        )
    ).scalars().first()
    if membership is not None:
        ws = (await db.execute(select(Workspace).where(Workspace.id == membership.workspace_id))).scalars().first()
        if ws is not None:
            return ws
    # Recover an owned workspace that lost its membership row (older crash).
    ws = (
        await db.execute(select(Workspace).where(Workspace.owner_id == user.id).order_by(Workspace.created_at.asc()))
    ).scalars().first()
    if ws is None:
        ws = Workspace(name="My Workspace", owner_id=user.id, settings={})
        db.add(ws)
        await db.flush()  # assign the id without committing
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    await db.commit()
    await db.refresh(ws)
    return ws


async def list_my_workspaces(db: AsyncSession, user: User) -> list[tuple[Workspace, str]]:
    rows = (
        await db.execute(
            select(Workspace, WorkspaceMember.role)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .where(WorkspaceMember.user_id == user.id)
            .order_by(Workspace.id.asc())
        )
    ).all()
    if rows:
        return [(ws, role) for ws, role in rows]
    ws = await ensure_default_workspace(db, user)
    return [(ws, "owner")]


async def get_workspace(
    db: AsyncSession,
    user: User,
    workspace_id: str | None = None,
    *,
    min_role: str = "viewer",
) -> tuple[Workspace, str]:
    if workspace_id is None:
        ws = await ensure_default_workspace(db, user)
        return ws, "owner" if ws.owner_id == user.id else (await workspace_role(db, ws.id, user.id) or "viewer")
    role = await workspace_role(db, workspace_id, user.id)
    ws = None
    if role is not None:
        ws = (await db.execute(select(Workspace).where(Workspace.id == workspace_id))).scalars().first()
    if ws is None or role is None or ROLE_ORDER.get(role, 0) < ROLE_ORDER.get(min_role, 1):
        raise HTTPException(status_code=404, detail="Workspace not found")
    return ws, role


async def write_audit(
    db: AsyncSession,
    *,
    workspace_id: str | None,
    actor_user_id: int | None,
    action: str,
    resource_type: str | None = None,
    resource_id: str | None = None,
    detail: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            workspace_id=workspace_id,
            actor_user_id=actor_id_or_none(actor_user_id),
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail={k: v for k, v in (detail or {}).items() if "key" not in k.lower() and "secret" not in k.lower()},
        )
    )
    await db.flush()


def actor_id_or_none(actor_user_id: int | None) -> int | None:
    return actor_user_id


def require_role(role: str, min_role: str) -> None:
    if ROLE_ORDER.get(role, 0) < ROLE_ORDER.get(min_role, 1):
        raise HTTPException(status_code=404, detail="Workspace not found")
