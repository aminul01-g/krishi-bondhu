"""Workspace tenancy helpers for platform routes.

Isolation rule: a resource outside the caller's workspace is indistinguishable
from a missing one (404, never 403 with details). Legacy users with no
workspace get a personal default workspace on first platform use.
"""

from __future__ import annotations

import asyncio

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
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


async def _find_workspace(db: AsyncSession, user_id: int) -> tuple[Workspace | None, bool]:
    """(workspace, has_membership) for the user's default workspace, if any.

    Takes the raw id (not the ORM object) so recovery lookups still work
    after a rollback has expired every instance in the session.
    """
    membership = (
        await db.execute(
            select(WorkspaceMember)
            .where(WorkspaceMember.user_id == user_id)
            .order_by(WorkspaceMember.id.asc())
        )
    ).scalars().first()
    if membership is not None:
        ws = (await db.execute(select(Workspace).where(Workspace.id == membership.workspace_id))).scalars().first()
        if ws is not None:
            return ws, True
    # Recover an owned workspace that lost its membership row (older crash).
    ws = (
        await db.execute(select(Workspace).where(Workspace.owner_id == user_id).order_by(Workspace.created_at.asc()))
    ).scalars().first()
    return ws, False


# Per-user locks serializing default-workspace creation within this process.
# The Postgres row lock (with_for_update below) covers multi-process deploys;
# on SQLite that lock is a no-op and concurrent first-load requests (e.g.
# StudioLayout + Overview both listing workspaces, or React dev double
# effects) raced to create two "My Workspace" rows (mission-six B-02).
_default_ws_locks: dict[int, asyncio.Lock] = {}


def _default_ws_lock(user_id: int) -> asyncio.Lock:
    lock = _default_ws_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        _default_ws_locks[user_id] = lock
    return lock


async def ensure_default_workspace(db: AsyncSession, user: User) -> Workspace:
    """Return the user's first workspace, creating one exactly once.

    Concurrency: on Postgres the user row is locked for the duration of the
    check-and-create. On SQLite (local dev) ``with_for_update`` locks nothing,
    and the Studio fires concurrent first-load requests — so the create is
    additionally guarded: if a racing transaction commits membership first,
    our insert raises IntegrityError, we roll back and return the winner's
    workspace instead of surfacing a 500 (mission-six B-02, found in live
    browser simulation). Workspace and membership are written in ONE
    transaction so a crash cannot leave an orphan workspace.
    """
    async with _default_ws_lock(user.id):
        return await _ensure_default_workspace_inner(db, user)


async def _ensure_default_workspace_inner(db: AsyncSession, user: User) -> Workspace:
    user_id = user.id
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())
    ws, has_membership = await _find_workspace(db, user_id)
    if ws is not None and has_membership:
        return ws
    try:
        if ws is None:
            ws = Workspace(name="My Workspace", owner_id=user_id, settings={})
            db.add(ws)
            await db.flush()  # assign the id without committing
        db.add(WorkspaceMember(workspace_id=ws.id, user_id=user_id, role="owner"))
        await db.commit()
        await db.refresh(ws)
        return ws
    except IntegrityError:
        await db.rollback()
        recovered, _ = await _find_workspace(db, user_id)
        if recovered is not None:
            return recovered
        raise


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
