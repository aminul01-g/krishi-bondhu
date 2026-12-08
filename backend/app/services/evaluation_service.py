"""RAG evaluation runs: deterministic retrieval metrics + labeled proxies.

A run snapshots its full configuration, retrieves per dataset item, optionally
generates an answer with the configured chat model (only when one is set),
and stores per-item results plus aggregate metrics. No LLM-judge numbers are
produced here; proxies are labeled in ``metrics.py`` definitions.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform_models import EvaluationItem, EvaluationRun, IngestionJob
from app.rag import metrics as metrics_mod
from app.rag.resolver import get_model_config
from app.rag.retrieval import build_context, retrieve_chunks
from app.services.playground_service import execute_chat

logger = logging.getLogger("evaluation")


async def _resolve_embedding(db, workspace_id, snapshot, kb_ids):
    emb_id = snapshot.get("embedding_model_config_id")
    cfg = await get_model_config(db, workspace_id, emb_id) if emb_id else None
    if cfg is None:
        from app.rag.resolver import default_model

        cfg = await default_model(db, workspace_id, "embedding")
    if cfg is None:
        return None
    from app.rag.resolver import resolve_adapter

    adapter, model_id = await resolve_adapter(db, workspace_id, cfg)
    return adapter, model_id


async def run_evaluation(db: AsyncSession, run: EvaluationRun) -> dict:
    run.status = "running"
    await db.commit()
    snapshot = run.config_snapshot or {}
    kb_ids = snapshot.get("knowledge_base_ids") or []
    method = snapshot.get("retrieval_method") or "hybrid"
    top_k = int(snapshot.get("top_k") or 5)
    threshold = snapshot.get("similarity_threshold")

    # Rebuild a lightweight RAGConfiguration-shaped namespace for execute_chat
    from app.models.platform_models import RAGConfiguration

    rag_cfg = None
    if run.rag_config_id:
        rag_cfg = (await db.execute(select(RAGConfiguration).where(RAGConfiguration.id == run.rag_config_id, RAGConfiguration.workspace_id == run.workspace_id))).scalars().first()
    if rag_cfg is None:
        rag_cfg = RAGConfiguration(
            workspace_id=run.workspace_id, name="(evaluation snapshot)",
            knowledge_base_ids=kb_ids, retrieval_method=method, top_k=top_k,
            similarity_threshold=threshold, chat_model_config_id=run.model_config_id,
            embedding_model_config_id=snapshot.get("embedding_model_config_id"),
            system_prompt=snapshot.get("system_prompt"),
            temperature=snapshot.get("temperature"), max_tokens=snapshot.get("max_tokens"),
        )

    chat_cfg = await get_model_config(db, run.workspace_id, run.model_config_id) if run.model_config_id else None
    emb_resolved = await _resolve_embedding(db, run.workspace_id, snapshot, kb_ids)

    items = list((await db.execute(select(EvaluationItem).where(EvaluationItem.dataset_id == run.dataset_id, EvaluationItem.workspace_id == run.workspace_id).order_by(EvaluationItem.created_at.asc()))).scalars().all())

    item_results: list[dict] = []
    for item in items:
        start = time.perf_counter()
        query_embedding = None
        if emb_resolved is not None:
            adapter, model_id = emb_resolved
            try:
                res = await adapter.embed([item.question], model_id)
                query_embedding = res.vectors[0] if res.vectors else None
            except Exception:
                query_embedding = None
        effective = method
        if method == "dense" and query_embedding is None:
            effective = "bm25"
        retrieved = await retrieve_chunks(
            db, workspace_id=run.workspace_id, knowledge_base_ids=kb_ids, query=item.question,
            method=effective, top_k=top_k, similarity_threshold=threshold, query_embedding=query_embedding,
        )
        m = metrics_mod.retrieval_metrics_for_item(
            [r.chunk_id for r in retrieved], [r.document_id for r in retrieved],
            list(item.expected_chunk_ids or []), list(item.expected_document_ids or []),
        )
        answer = ""
        token_usage = None
        if chat_cfg is not None:
            try:
                # Reuse the playground executor for generation (it re-retrieves
                # consistently with the run configuration and writes a trace).
                out = await execute_chat(
                    db, workspace_id=run.workspace_id, user_id=0, message=item.question,
                    rag_cfg=rag_cfg, chat_model_cfg=chat_cfg, operation="evaluation",
                )
                answer = out.get("answer", "")
                token_usage = out.get("token_usage")
                m.update(metrics_mod.answer_proxies(answer, build_context(retrieved), item.reference_answer))
            except Exception as exc:
                m.update(metrics_mod.answer_proxies("", build_context(retrieved), item.reference_answer))
                m["generation_error"] = str(getattr(exc, "message", exc))[:500]
        else:
            m.update(metrics_mod.answer_proxies("", build_context(retrieved), item.reference_answer))
        m.update({
            "item_id": item.id,
            "question": item.question,
            "retrieved_chunk_ids": [r.chunk_id for r in retrieved],
            "retrieved_document_ids": [r.document_id for r in retrieved],
            "answer": answer,
            "token_usage": token_usage,
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        })
        item_results.append(m)
        # Copy assignment: SQLAlchemy does not detect in-place JSON list mutation.
        run.results = list(item_results)
        await db.commit()

    run.metrics = metrics_mod.aggregate(item_results)
    run.results = list(item_results)
    run.status = "completed"
    run.finished_at = datetime.now(timezone.utc)
    run.error = None
    await db.commit()
    return run.metrics or {}


async def process_evaluation_job(db: AsyncSession, job: IngestionJob) -> bool:
    job_id = job.id
    run_id = (job.payload or {}).get("evaluation_run_id")
    job.status = "running"
    job.stage = "evaluating"
    job.started_at = datetime.now(timezone.utc)
    await db.commit()
    try:
        run = (await db.execute(select(EvaluationRun).where(EvaluationRun.id == run_id, EvaluationRun.workspace_id == job.workspace_id))).scalars().first()
        if run is None:
            raise ValueError("Evaluation run no longer exists")
        metrics = await run_evaluation(db, run)
        job.status = "completed"
        job.stage = "completed"
        job.progress = 100
        job.result = {"evaluation_run_id": run.id, "metrics": {k: v for k, v in metrics.items() if k != "metric_definitions"}}
        job.finished_at = datetime.now(timezone.utc)
        await db.commit()
        return True
    except Exception as exc:
        await db.rollback()
        job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().first()
        if job is None:  # pragma: no cover
            return False
        job.attempts = (job.attempts or 0) + 1
        job.error = f"{exc.__class__.__name__}: {exc}"[:2000]
        if job.attempts < (job.max_attempts or 1):
            job.status = "pending"
            job.stage = "retry_scheduled"
        else:
            job.status = "failed"
            job.stage = "failed"
            job.finished_at = datetime.now(timezone.utc)
        await db.commit()
        return False
