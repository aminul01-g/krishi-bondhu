"""Persistent DB-poll background worker.

Generalizes the legacy ``task_worker`` loop: jobs live in ``ingestion_jobs``
with status/attempts/progress, are claimed in FIFO order, and are dispatched
by ``job_type`` (ingest/reembed -> RAG pipeline, evaluate -> evaluation
service, workflow -> workflow service). Works unchanged on SQLite and
Postgres, needs no broker, and is directly testable via :func:`process_job_by_id`.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import AsyncSessionLocal
from app.models.platform_models import IngestionJob

logger = logging.getLogger("platform_worker")

# A worker that dies mid-job leaves the row in ``running`` forever. After this
# lease the job is requeued (or failed when attempts are exhausted).
JOB_LEASE_SECONDS = int(os.getenv("JOB_LEASE_SECONDS", "900"))


async def requeue_expired_jobs(db: AsyncSession) -> int:
    """Return jobs whose worker lease expired to the queue.

    Portable across SQLite/Postgres: the comparison is done by the database on
    ``started_at`` and the decision is applied per row in Python.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=JOB_LEASE_SECONDS)
    stale = (
        await db.execute(
            select(IngestionJob).where(
                IngestionJob.status == "running",
                IngestionJob.started_at.is_not(None),
                IngestionJob.started_at < cutoff,
            )
        )
    ).scalars().all()
    if not stale:
        return 0
    now = datetime.now(timezone.utc)
    for job in stale:
        if (job.attempts or 0) >= (job.max_attempts or 1):
            job.status = "failed"
            job.error = "worker lease expired after maximum attempts"
            job.finished_at = now
        else:
            job.status = "pending"
            job.started_at = None
            job.error = "requeued: worker lease expired"
    await db.commit()
    logger.warning("Requeued %s expired job(s)", len(stale))
    return len(stale)


async def process_job(db: AsyncSession, job: IngestionJob) -> bool:
    """Dispatch one job. Returns True when it completed."""
    job_type = job.job_type or "ingest"
    if job_type in ("ingest", "reembed"):
        from app.rag.ingestion import process_ingestion_job

        return await process_ingestion_job(db, job)
    if job_type == "evaluate":
        from app.services.evaluation_service import process_evaluation_job

        return await process_evaluation_job(db, job)
    if job_type == "workflow":
        from app.services.workflow_service import process_workflow_job

        return await process_workflow_job(db, job)
    job.status = "failed"
    job.stage = "failed"
    job.error = f"Unsupported job type '{job_type}'"
    await db.commit()
    return False


async def process_job_by_id(job_id: str) -> bool | None:
    """Process a specific job (used by tests and the retry endpoint)."""
    async with AsyncSessionLocal() as db:
        job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().first()
        if job is None:
            return None
        return await process_job(db, job)


async def process_next_job() -> bool:
    """Atomically claim and process the oldest pending job.

    The claim is a conditional UPDATE (pending → running) checked by rowcount,
    so two workers polling simultaneously cannot execute the same job twice
    (previously a plain SELECT-then-process race). Returns True if a job was
    claimed/process­ed or another worker claimed it (avoids busy-looping).
    """
    from sqlalchemy import update as _update

    async with AsyncSessionLocal() as db:
        candidate_id = (
            await db.execute(
                select(IngestionJob.id)
                .where(IngestionJob.status == "pending")
                .order_by(IngestionJob.created_at.asc())
                .limit(1)
            )
        ).scalars().first()
        if candidate_id is None:
            # Idle: recover jobs stranded by a dead worker before sleeping.
            await requeue_expired_jobs(db)
            return False
        claim = await db.execute(
            _update(IngestionJob)
            .where(IngestionJob.id == candidate_id, IngestionJob.status == "pending")
            .values(status="running", started_at=datetime.now(timezone.utc))
        )
        await db.commit()
        if (claim.rowcount or 0) == 0:
            return True  # another worker claimed it first
        job = (await db.execute(select(IngestionJob).where(IngestionJob.id == candidate_id))).scalars().one()
        await process_job(db, job)
        return True


async def platform_worker_loop() -> None:
    logger.info("Platform background worker started (DB-poll)")
    while True:
        try:
            worked = await process_next_job()
            if not worked:
                await asyncio.sleep(2)
        except asyncio.CancelledError:
            logger.info("Platform worker stopping")
            raise
        except Exception as exc:  # never let the loop die on one bad job
            logger.warning("Platform worker loop error: %s", exc.__class__.__name__)
            await asyncio.sleep(5)
