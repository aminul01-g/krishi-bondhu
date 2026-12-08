"""Regression tests for B-02 (found by live browser simulation):

1. Stdlib-logging fallback must accept structlog-style kwargs instead of
   raising TypeError inside error handlers.
2. ensure_default_workspace must survive a racing first-create: the loser
   rolls back and returns the winner's workspace (no 500 on first login).
"""

import logging

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.logging import _StdlibCompatLogger, get_logger


def test_compat_logger_accepts_structlog_kwargs(caplog):
    log = _StdlibCompatLogger(logging.getLogger("test.compat"))
    with caplog.at_level(logging.WARNING):
        log.warning("Cache miss", error="boom", code=42)
        log.error("Failed thing", exc="some string error")
    assert "Cache miss" in caplog.text and "code=42" in caplog.text
    assert "Failed thing" in caplog.text


def test_compat_logger_exception_with_exc_kwarg_and_instance(caplog):
    log = _StdlibCompatLogger(logging.getLogger("test.compat2"))
    try:
        raise ValueError("kapow")
    except ValueError as exc:
        with caplog.at_level(logging.ERROR):
            log.exception("Unhandled", exc=str(exc))       # main.py:119 pattern
            log.exception("With instance", exc=exc)        # exception-instance pattern
            log.exception("Plain", code="X1")              # no exc at all
    assert "Unhandled" in caplog.text and "With instance" in caplog.text
    assert "kapow" in caplog.text


def test_get_logger_fallback_does_not_raise_on_kwargs():
    log = get_logger("test.kb.main")
    # structlog path accepts kwargs natively; compat path folds them in.
    log.info("hello", detail={"a": 1})
    log.exception("oops", exc="e")


@pytest.fixture()
async def ws_engine(tmp_path):
    from app.models.db_models import Base

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/race.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.mark.asyncio
async def test_ensure_default_workspace_idempotent_sequential(ws_engine):
    from sqlalchemy import select

    from app.core.platform_deps import ensure_default_workspace
    from app.models.db_models import User
    from app.models.platform_models import Workspace

    factory = async_sessionmaker(ws_engine, expire_on_commit=False)
    async with factory() as db:
        user = User(id=9101, username="race_user", hashed_password="x", external_id="race-9101")
        db.add(user)
        await db.commit()
        ws1 = await ensure_default_workspace(db, user)
        ws2 = await ensure_default_workspace(db, user)
        assert ws1.id == ws2.id
        rows = (await db.execute(select(Workspace).where(Workspace.owner_id == user.id))).scalars().all()
        assert len(rows) == 1


@pytest.mark.asyncio
async def test_ensure_default_workspace_concurrent_first_create(ws_engine):
    """Two concurrent first-load calls (separate sessions) must yield ONE
    default workspace — the lock + recovery contract (B-02)."""
    import asyncio

    from sqlalchemy import select

    from app.core.platform_deps import ensure_default_workspace
    from app.models.db_models import User
    from app.models.platform_models import Workspace

    factory = async_sessionmaker(ws_engine, expire_on_commit=False)
    async with factory() as db:
        db.add(User(id=9103, username="race_user3", hashed_password="x", external_id="race-9103"))
        await db.commit()

    async def _first():
        async with factory() as s:
            u = await s.get(User, 9103)
            return (await ensure_default_workspace(s, u)).id

    ids = await asyncio.gather(_first(), _first(), _first())
    assert len(set(ids)) == 1
    async with factory() as db:
        rows = (await db.execute(select(Workspace).where(Workspace.owner_id == 9103))).scalars().all()
        assert len(rows) == 1


@pytest.mark.asyncio
async def test_ensure_default_workspace_recovers_from_lost_race(ws_engine, monkeypatch):
    """Faithful race simulation: the loser's first lookup runs *before* the
    winner commits (returns nothing -> create path), the winner then commits,
    and the loser's commit collides (IntegrityError). Recovery must return
    the winner's workspace instead of propagating a 500."""
    import app.core.platform_deps as deps
    from app.core.platform_deps import ensure_default_workspace
    from app.models.db_models import User
    from app.models.platform_models import Workspace, WorkspaceMember

    factory = async_sessionmaker(ws_engine, expire_on_commit=False)
    async with factory() as db:
        user = User(id=9102, username="race_user2", hashed_password="x", external_id="race-9102")
        db.add(user)
        await db.commit()

    async with factory() as winner_db:
        winner_ws = Workspace(name="My Workspace", owner_id=user.id, settings={})
        winner_db.add(winner_ws)
        await winner_db.flush()
        winner_db.add(WorkspaceMember(workspace_id=winner_ws.id, user_id=user.id, role="owner"))
        await winner_db.commit()
        winner_id = winner_ws.id

    real_find = deps._find_workspace
    find_calls = {"n": 0}

    async def racing_find(db, u):
        find_calls["n"] += 1
        if find_calls["n"] == 1:
            return None, False  # loser's lookup ran before winner committed
        return await real_find(db, u)

    monkeypatch.setattr(deps, "_find_workspace", racing_find)

    async with factory() as loser_db:
        loser_user = await loser_db.get(User, user.id)

        async def racing_commit():
            raise IntegrityError(
                "INSERT INTO workspace_members ...", {}, Exception("UNIQUE constraint failed")
            )

        loser_db.commit = racing_commit  # type: ignore[method-assign]
        ws = await ensure_default_workspace(loser_db, loser_user)
        assert ws.id == winner_id
        assert find_calls["n"] >= 2  # initial miss + recovery lookup
