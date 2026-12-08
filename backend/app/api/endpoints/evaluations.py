"""Evaluation datasets, items, and run creation (worker executes runs)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models.platform_models import (
    EvaluationDataset,
    EvaluationItem,
    EvaluationRun,
    IngestionJob,
    RAGConfiguration,
)
from app.rag.metrics import METRIC_DEFINITIONS
from app.rag.resolver import get_model_config

from .platform_common import page_meta, paginate_params, resolve_workspace

router = APIRouter()


class DatasetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None


class ItemCreate(BaseModel):
    question: str = Field(..., min_length=1)
    reference_answer: str | None = None
    expected_document_ids: list[str] | None = None
    expected_chunk_ids: list[str] | None = None
    metadata: dict | None = None


class RunCreate(BaseModel):
    rag_config_id: str | None = None
    model_config_id: str | None = None
    knowledge_base_ids: list[str] | None = None


def serialize_dataset(d, item_count: int | None = None) -> dict:
    return {
        "id": d.id, "workspace_id": d.workspace_id, "name": d.name, "description": d.description,
        "item_count": item_count,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


def serialize_item(i) -> dict:
    return {
        "id": i.id, "dataset_id": i.dataset_id, "question": i.question,
        "reference_answer": i.reference_answer,
        "expected_document_ids": i.expected_document_ids or [],
        "expected_chunk_ids": i.expected_chunk_ids or [],
        "metadata": i.item_metadata or {},
        "created_at": i.created_at.isoformat() if i.created_at else None,
    }


def serialize_run(r) -> dict:
    return {
        "id": r.id, "workspace_id": r.workspace_id, "dataset_id": r.dataset_id,
        "rag_config_id": r.rag_config_id, "model_config_id": r.model_config_id,
        "status": r.status, "metrics": r.metrics, "results": r.results,
        "config_snapshot": r.config_snapshot or {}, "error": r.error,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
    }


async def _get_dataset(db, workspace_id, dataset_id):
    d = (await db.execute(select(EvaluationDataset).where(EvaluationDataset.id == dataset_id, EvaluationDataset.workspace_id == workspace_id))).scalars().first()
    if d is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return d


async def _item_count(db, workspace_id, dataset_id) -> int:
    return int((await db.execute(select(func.count(EvaluationItem.id)).where(EvaluationItem.workspace_id == workspace_id, EvaluationItem.dataset_id == dataset_id))).scalar() or 0)


@router.get("/evaluation-datasets")
async def list_datasets(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    rows = (await db.execute(select(EvaluationDataset).where(EvaluationDataset.workspace_id == ws.id).order_by(EvaluationDataset.created_at.desc()))).scalars().all()
    return {"datasets": [serialize_dataset(d, await _item_count(db, ws.id, d.id)) for d in rows], "metric_definitions": METRIC_DEFINITIONS}


@router.post("/evaluation-datasets", status_code=201)
async def create_dataset(body: DatasetCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    d = EvaluationDataset(workspace_id=ws.id, name=body.name.strip(), description=body.description)
    db.add(d)
    await db.commit()
    await db.refresh(d)
    return serialize_dataset(d, 0)


@router.post("/evaluation-datasets/seed-bengali-agriculture", status_code=201)
async def seed_bengali_dataset(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    """Seed the bundled realistic BD-agriculture dataset into this workspace.

    Idempotent by dataset name: seeding twice returns the existing dataset
    with ``already_seeded=true`` instead of duplicating items.
    """
    from app.rag.eval_dataset import load_bengali_dataset

    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    data = load_bengali_dataset()
    existing = (await db.execute(
        select(EvaluationDataset).where(
            EvaluationDataset.workspace_id == ws.id, EvaluationDataset.name == data["name"]
        )
    )).scalars().first()
    if existing is not None:
        return {**serialize_dataset(existing, await _item_count(db, ws.id, existing.id)),
                "already_seeded": True, "seeded_items": 0}
    dataset = EvaluationDataset(workspace_id=ws.id, name=data["name"], description=data.get("description"))
    db.add(dataset)
    await db.flush()
    for item in data["items"]:
        db.add(EvaluationItem(
            workspace_id=ws.id,
            dataset_id=dataset.id,
            question=item["question"],
            reference_answer=item.get("reference_answer"),
            expected_document_ids=item.get("expected_document_ids") or [],
            expected_chunk_ids=[],
            item_metadata={
                "seed_id": item.get("id"),
                "category": item.get("category"),
                "language": item.get("language"),
                "dataset_version": data.get("version"),
            },
        ))
    await db.commit()
    await db.refresh(dataset)
    return {**serialize_dataset(dataset, len(data["items"])),
            "already_seeded": False, "seeded_items": len(data["items"])}


@router.delete("/evaluation-datasets/{dataset_id}")
async def delete_dataset(dataset_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    d = await _get_dataset(db, ws.id, dataset_id)
    await db.execute(delete(EvaluationItem).where(EvaluationItem.dataset_id == d.id))
    await db.execute(delete(EvaluationRun).where(EvaluationRun.dataset_id == d.id))
    await db.delete(d)
    await db.commit()
    return {"deleted": True}


@router.get("/evaluation-datasets/{dataset_id}/items")
async def list_items(dataset_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db), page: int = 1, page_size: int = 50):
    ws, _, _ = ws_role
    d = await _get_dataset(db, ws.id, dataset_id)
    page, page_size = paginate_params(page, page_size)
    stmt = select(EvaluationItem).where(EvaluationItem.dataset_id == d.id, EvaluationItem.workspace_id == ws.id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(EvaluationItem.created_at.asc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return {"items": [serialize_item(i) for i in rows], **page_meta(int(total), page, page_size)}


@router.post("/evaluation-datasets/{dataset_id}/items", status_code=201)
async def create_item(dataset_id: str, body: ItemCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    d = await _get_dataset(db, ws.id, dataset_id)
    item = EvaluationItem(
        workspace_id=ws.id, dataset_id=d.id, question=body.question.strip(),
        reference_answer=body.reference_answer,
        expected_document_ids=body.expected_document_ids or [],
        expected_chunk_ids=body.expected_chunk_ids or [],
        item_metadata=body.metadata or {},
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return serialize_item(item)


@router.delete("/evaluation-datasets/{dataset_id}/items/{item_id}")
async def delete_item(dataset_id: str, item_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    d = await _get_dataset(db, ws.id, dataset_id)
    item = (await db.execute(select(EvaluationItem).where(EvaluationItem.id == item_id, EvaluationItem.dataset_id == d.id, EvaluationItem.workspace_id == ws.id))).scalars().first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    await db.delete(item)
    await db.commit()
    return {"deleted": True}


@router.post("/evaluation-datasets/{dataset_id}/runs", status_code=201)
async def create_run(dataset_id: str, body: RunCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    dataset = await _get_dataset(db, ws.id, dataset_id)
    rag_cfg = None
    if body.rag_config_id:
        rag_cfg = (await db.execute(select(RAGConfiguration).where(RAGConfiguration.id == body.rag_config_id, RAGConfiguration.workspace_id == ws.id))).scalars().first()
        if rag_cfg is None:
            raise HTTPException(status_code=404, detail="RAG configuration not found")
    model_id = body.model_config_id or (rag_cfg.chat_model_config_id if rag_cfg else None)
    if model_id:
        m = await get_model_config(db, ws.id, model_id)
        if m is None:
            raise HTTPException(status_code=404, detail="Model not found in this workspace")
    kb_ids = body.knowledge_base_ids or (list(rag_cfg.knowledge_base_ids or []) if rag_cfg else [])
    snapshot = {
        "knowledge_base_ids": kb_ids,
        "retrieval_method": rag_cfg.retrieval_method if rag_cfg else "hybrid",
        "top_k": rag_cfg.top_k if rag_cfg else 5,
        "similarity_threshold": rag_cfg.similarity_threshold if rag_cfg else None,
        "embedding_model_config_id": rag_cfg.embedding_model_config_id if rag_cfg else None,
        "chat_model_config_id": model_id,
        "system_prompt": rag_cfg.system_prompt if rag_cfg else None,
        "temperature": rag_cfg.temperature if rag_cfg else None,
        "max_tokens": rag_cfg.max_tokens if rag_cfg else None,
    }
    run = EvaluationRun(
        workspace_id=ws.id, dataset_id=dataset.id, rag_config_id=body.rag_config_id,
        model_config_id=model_id, status="pending", config_snapshot=snapshot,
    )
    db.add(run)
    await db.flush()
    job = IngestionJob(
        workspace_id=ws.id, job_type="evaluate", status="pending",
        payload={"evaluation_run_id": run.id, "dataset_id": dataset.id},
        idempotency_key=f"evaluate:{run.id}",
    )
    db.add(job)
    await db.commit()
    await db.refresh(run)
    await db.refresh(job)
    return {"run": serialize_run(run), "job_id": job.id}


@router.get("/evaluation-runs")
async def list_runs(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db), page: int = 1, page_size: int = 50):
    ws, _, _ = ws_role
    page, page_size = paginate_params(page, page_size)
    stmt = select(EvaluationRun).where(EvaluationRun.workspace_id == ws.id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(EvaluationRun.created_at.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return {"runs": [serialize_run(r) for r in rows], **page_meta(int(total), page, page_size)}


@router.get("/evaluation-runs/{run_id}")
async def get_run(run_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    run = (await db.execute(select(EvaluationRun).where(EvaluationRun.id == run_id, EvaluationRun.workspace_id == ws.id))).scalars().first()
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    return serialize_run(run)
