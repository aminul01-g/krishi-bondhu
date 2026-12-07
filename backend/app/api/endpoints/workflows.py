"""Visual workflows: CRUD (validated graph) + execution via background jobs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models.platform_models import IngestionJob, Workflow, WorkflowExecution
from app.services.workflow_service import SUPPORTED_NODE_TYPES, validate_graph

from .platform_common import page_meta, paginate_params, resolve_workspace

router = APIRouter()


class WorkflowCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    graph: dict = Field(default_factory=dict)
    is_enabled: bool = True


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    graph: dict | None = None
    is_enabled: bool | None = None


class ExecuteRequest(BaseModel):
    inputs: dict | None = None


def serialize_workflow(w) -> dict:
    return {
        "id": w.id, "workspace_id": w.workspace_id, "name": w.name, "description": w.description,
        "graph": w.graph or {"nodes": [], "edges": []}, "is_enabled": bool(w.is_enabled),
        "created_at": w.created_at.isoformat() if w.created_at else None,
        "updated_at": w.updated_at.isoformat() if w.updated_at else None,
    }


def serialize_execution(e) -> dict:
    return {
        "id": e.id, "workspace_id": e.workspace_id, "workflow_id": e.workflow_id,
        "status": e.status, "inputs": e.inputs or {}, "node_results": e.node_results,
        "error": e.error,
        "created_at": e.created_at.isoformat() if e.created_at else None,
        "started_at": e.started_at.isoformat() if e.started_at else None,
        "finished_at": e.finished_at.isoformat() if e.finished_at else None,
    }


async def _get_workflow(db, workspace_id, workflow_id):
    w = (await db.execute(select(Workflow).where(Workflow.id == workflow_id, Workflow.workspace_id == workspace_id))).scalars().first()
    if w is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return w


@router.get("/workflows/node-types")
async def node_types():
    return {"node_types": sorted(SUPPORTED_NODE_TYPES)}


@router.get("/workflows")
async def list_workflows(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    rows = (await db.execute(select(Workflow).where(Workflow.workspace_id == ws.id).order_by(Workflow.created_at.desc()))).scalars().all()
    return {"workflows": [serialize_workflow(w) for w in rows]}


@router.post("/workflows", status_code=201)
async def create_workflow(body: WorkflowCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    graph = body.graph or {"nodes": [], "edges": []}
    if graph.get("nodes"):
        errors = validate_graph(graph)
        if errors:
            raise HTTPException(status_code=400, detail={"message": "Invalid workflow graph", "errors": errors})
    w = Workflow(workspace_id=ws.id, name=body.name.strip(), description=body.description, graph=graph, is_enabled=body.is_enabled)
    db.add(w)
    await db.commit()
    await db.refresh(w)
    return serialize_workflow(w)


@router.get("/workflows/{workflow_id}")
async def get_workflow(workflow_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    return serialize_workflow(await _get_workflow(db, ws.id, workflow_id))


@router.patch("/workflows/{workflow_id}")
async def update_workflow(workflow_id: str, body: WorkflowUpdate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    w = await _get_workflow(db, ws.id, workflow_id)
    data = body.model_dump(exclude_unset=True)
    if "graph" in data and data["graph"]:
        errors = validate_graph(data["graph"])
        if errors:
            raise HTTPException(status_code=400, detail={"message": "Invalid workflow graph", "errors": errors})
    for key, value in data.items():
        if value is not None:
            setattr(w, key, value)
    await db.commit()
    await db.refresh(w)
    return serialize_workflow(w)


@router.delete("/workflows/{workflow_id}")
async def delete_workflow(workflow_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    w = await _get_workflow(db, ws.id, workflow_id)
    await db.delete(w)
    await db.commit()
    return {"deleted": True}


@router.post("/workflows/{workflow_id}/execute", status_code=201)
async def execute_workflow_ep(workflow_id: str, body: ExecuteRequest, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    w = await _get_workflow(db, ws.id, workflow_id)
    if not (w.graph or {}).get("nodes"):
        raise HTTPException(status_code=400, detail="Workflow has no nodes to execute")
    errors = validate_graph(w.graph or {})
    if errors:
        raise HTTPException(status_code=400, detail={"message": "Invalid workflow graph", "errors": errors})
    execution = WorkflowExecution(workspace_id=ws.id, workflow_id=w.id, status="pending", inputs=body.inputs or {})
    db.add(execution)
    await db.flush()
    job = IngestionJob(
        workspace_id=ws.id, job_type="workflow", status="pending",
        payload={"workflow_execution_id": execution.id, "workflow_id": w.id},
        idempotency_key=f"workflow:{execution.id}",
    )
    db.add(job)
    await db.commit()
    await db.refresh(execution)
    await db.refresh(job)
    return {"execution": serialize_execution(execution), "job_id": job.id}


@router.get("/workflows/{workflow_id}/executions")
async def list_executions(workflow_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db), page: int = 1, page_size: int = 50):
    ws, _, _ = ws_role
    w = await _get_workflow(db, ws.id, workflow_id)
    page, page_size = paginate_params(page, page_size)
    stmt = select(WorkflowExecution).where(WorkflowExecution.workflow_id == w.id, WorkflowExecution.workspace_id == ws.id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(WorkflowExecution.created_at.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return {"executions": [serialize_execution(e) for e in rows], **page_meta(int(total), page, page_size)}


@router.get("/workflows/executions/{execution_id}")
async def get_execution(execution_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    e = (await db.execute(select(WorkflowExecution).where(WorkflowExecution.id == execution_id, WorkflowExecution.workspace_id == ws.id))).scalars().first()
    if e is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    return serialize_execution(e)
