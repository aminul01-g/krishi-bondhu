"""Default-workspace identity tests.

Regression for a real duplicate found while operating the app: one user had
two identical "My Workspace" rows because concurrent first requests both saw
no membership. The farmer chat resolved the empty one while the Studio models
lived in the other, so the assistant said "LLM provider is not configured".
"""

import uuid

from sqlalchemy import func, select

from app.core.platform_deps import ensure_default_workspace
from app.models.db_models import User
from app.models.platform_models import Workspace, WorkspaceMember


def _new_user(prefix: str) -> User:
    uid = 5000 + (uuid.uuid4().int % 900000)
    return User(id=uid, username=f"{prefix}_{uid}", hashed_password="x", external_id=f"ext-{uid}")


async def _memberships(db_session, user_id: int) -> int:
    return int(
        (await db_session.execute(select(func.count()).select_from(WorkspaceMember).where(WorkspaceMember.user_id == user_id))).scalar()
        or 0
    )


async def test_ensure_default_workspace_is_idempotent(db_session):
    user = _new_user("ws_idem")
    db_session.add(user)
    await db_session.commit()

    first = await ensure_default_workspace(db_session, user)
    second = await ensure_default_workspace(db_session, user)

    assert first.id == second.id
    assert await _memberships(db_session, user.id) == 1


async def test_ensure_default_workspace_recovers_orphan_workspace(db_session):
    """A workspace that lost its membership row is adopted, not duplicated."""
    user = _new_user("ws_orphan")
    db_session.add(user)
    await db_session.flush()
    orphan = Workspace(name="My Workspace", owner_id=user.id, settings={})
    db_session.add(orphan)
    await db_session.commit()

    ws = await ensure_default_workspace(db_session, user)

    assert ws.id == orphan.id
    all_ws = (await db_session.execute(select(Workspace).where(Workspace.owner_id == user.id))).scalars().all()
    assert len(all_ws) == 1
    assert await _memberships(db_session, user.id) == 1
