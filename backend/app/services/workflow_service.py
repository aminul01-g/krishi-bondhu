"""Workflow execution over real services only.

Supported node types (each backed by an implemented handler):
* ``ingest_from_text`` — create a document from input text and run the full
  ingestion pipeline (parse/chunk/embed/index).
* ``kb_retrieve`` — retrieve chunks from configured knowledge bases.
* ``llm_generate`` — chat generation with a configured model.
* ``summarize`` — llm_generate with a summarization prompt.
* ``output`` — passes the previous node's output through.

Graphs are validated (nodes exist, edges reference real nodes, node types are
supported, no cycles) before execution. Unknown types are rejected at save
and at run time — there are no decorative nodes.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform_models import (
    Document,
    DocumentVersion,
    IngestionJob,
    Workflow,
    WorkflowExecution,
)
from app.rag.ingestion import process_ingestion_job
from app.rag.resolver import get_model_config, resolve_adapter
from app.rag.retrieval import build_context, retrieve_chunks
from app.rag.storage import store_bytes
from app.services.playground_service import execute_chat

logger = logging.getLogger("workflow")

SUPPORTED_NODE_TYPES = {"ingest_from_text", "kb_retrieve", "llm_generate", "summarize", "output"}


def validate_graph(graph: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(graph, dict):
        return ["Graph must be an object with nodes and edges"]
    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list) or not nodes:
        return ["Graph must contain at least one node"]
    if edges is None:
        edges = []
    if not isinstance(edges, list):
        return ["Graph edges must be a list"]
    ids: set[str] = set()
    for n in nodes:
        if not isinstance(n, dict) or not n.get("id") or not n.get("type"):
            errors.append("Every node needs an id and a type")
            continue
        if n["id"] in ids:
            errors.append(f"Duplicate node id '{n['id']}'")
        ids.add(n["id"])
        if n["type"] not in SUPPORTED_NODE_TYPES:
            errors.append(f"Unsupported node type '{n['type']}' on node '{n['id']}'. Supported: {sorted(SUPPORTED_NODE_TYPES)}")
    for e in edges:
        if not isinstance(e, dict) or e.get("source") not in ids or e.get("target") not in ids:
            errors.append(f"Edge references an unknown node: {e}")
    if not errors:
        try:
            _topo_order(nodes, edges)
        except ValueError as exc:
            errors.append(str(exc))
    return errors


def _topo_order(nodes: list[dict], edges: list[dict]) -> list[dict]:
    by_id = {n["id"]: n for n in nodes}
    indegree = {n["id"]: 0 for n in nodes}
    outgoing: dict[str, list[str]] = {n["id"]: [] for n in nodes}
    for e in edges:
        outgoing[e["source"]].append(e["target"])
        indegree[e["target"]] += 1
    ready = [n["id"] for n in nodes if indegree[n["id"]] == 0]
    order: list[str] = []
    while ready:
        current = ready.pop(0)
        order.append(current)
        for nxt in outgoing.get(current, []):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
    if len(order) != len(nodes):
        raise ValueError("Workflow graph contains a cycle")
    return [by_id[i] for i in order]


async def _embed_for_retrieve(db, workspace_id, cfg_ids, kb_ids, query):
    for emb_id in cfg_ids:
        if not emb_id:
            continue
        cfg = await get_model_config(db, workspace_id, emb_id)
        if cfg is None:
            continue
        adapter, model_id = await resolve_adapter(db, workspace_id, cfg)
        try:
            res = await adapter.embed([query], model_id)
            return res.vectors[0] if res.vectors else None
        except Exception:
            return None
    from app.rag.resolver import default_model

    cfg = await default_model(db, workspace_id, "embedding")
    if cfg is None:
        return None
    adapter, model_id = await resolve_adapter(db, workspace_id, cfg)
    try:
        res = await adapter.embed([query], model_id)
        return res.vectors[0] if res.vectors else None
    except Exception:
        return None


async def execute_workflow(db: AsyncSession, execution: WorkflowExecution, workflow: Workflow) -> dict:
    errors = validate_graph(workflow.graph or {})
    if errors:
        raise ValueError("; ".join(errors))
    nodes = _topo_order(workflow.graph["nodes"], workflow.graph.get("edges") or [])
    inputs = execution.inputs or {}
    node_results: dict[str, dict] = {}
    previous: dict = {}
    query_text = str(inputs.get("query") or inputs.get("text") or previous.get("text") or "")

    for node in nodes:
        start = time.perf_counter()
        ntype = node["type"]
        cfg = node.get("config") or {}
        try:
            if ntype == "output":
                output = {"text": previous.get("text", ""), "sources": previous.get("sources", [])}
            elif ntype == "ingest_from_text":
                text_value = str(inputs.get("text") or previous.get("text") or cfg.get("text") or "")
                if not text_value:
                    raise ValueError("ingest_from_text needs input text (inputs.text or previous node output)")
                kb_id = cfg.get("knowledge_base_id") or inputs.get("knowledge_base_id")
                if not kb_id:
                    raise ValueError("ingest_from_text needs config.knowledge_base_id")
                title = str(cfg.get("title") or inputs.get("title") or "Workflow document")
                data = text_value.encode()
                doc = Document(
                    workspace_id=execution.workspace_id, knowledge_base_id=kb_id,
                    title=title, filename=f"{title}.txt", source_type="upload",
                    mime_type="text/plain", size_bytes=len(data), status="pending",
                    current_version=1, doc_metadata={"workflow_execution_id": execution.id},
                )
                db.add(doc)
                await db.flush()
                path = store_bytes(execution.workspace_id, doc.id, doc.filename, data)
                db.add(DocumentVersion(workspace_id=execution.workspace_id, document_id=doc.id, version=1,
                                       storage_path=path, size_bytes=len(data), mime_type="text/plain"))
                await db.commit()
                job = IngestionJob(workspace_id=execution.workspace_id, knowledge_base_id=kb_id,
                                   document_id=doc.id, job_type="ingest", max_attempts=1)
                db.add(job)
                await db.commit()
                await db.refresh(job)
                ok = await process_ingestion_job(db, job)
                if not ok:
                    raise ValueError(f"Ingestion failed: {job.error}")
                output = {"document_id": doc.id, "chunk_count": (job.result or {}).get("chunk_count"),
                          "text": text_value[:2000]}
            elif ntype == "kb_retrieve":
                q = str(cfg.get("query") or query_text or previous.get("text") or "")
                if not q:
                    raise ValueError("kb_retrieve needs a query (config.query, inputs.query, or previous output)")
                kb_ids = cfg.get("knowledge_base_ids") or ([cfg["knowledge_base_id"]] if cfg.get("knowledge_base_id") else [])
                emb_vector = await _embed_for_retrieve(db, execution.workspace_id, [cfg.get("embedding_model_config_id")], kb_ids, q)
                found = await retrieve_chunks(
                    db, workspace_id=execution.workspace_id, knowledge_base_ids=list(kb_ids), query=q,
                    method=cfg.get("method") or "hybrid", top_k=int(cfg.get("top_k") or 5),
                    similarity_threshold=cfg.get("similarity_threshold"), query_embedding=emb_vector,
                )
                citations = [r.to_citation(i) for i, r in enumerate(found, 1)]
                output = {"text": build_context(found), "sources": citations, "query": q}
            elif ntype in ("llm_generate", "summarize"):
                chat_cfg = None
                if cfg.get("model_config_id"):
                    chat_cfg = await get_model_config(db, execution.workspace_id, cfg["model_config_id"])
                prompt_instruction = (
                    "Summarize the following text concisely." if ntype == "summarize"
                    else "Answer the user's question using the provided context."
                )
                question = str(cfg.get("prompt") or query_text or previous.get("text") or "")
                context = previous.get("text") if previous and previous.get("text") != question else ""
                message = f"{prompt_instruction}\n\nContext:\n{context}\n\nRequest:\n{question}" if context else f"{prompt_instruction}\n\n{question}"
                from app.models.platform_models import RAGConfiguration

                rag_cfg = RAGConfiguration(
                    workspace_id=execution.workspace_id, name="(workflow)",
                    knowledge_base_ids=cfg.get("knowledge_base_ids") or [],
                    retrieval_method=cfg.get("method") or "hybrid", top_k=int(cfg.get("top_k") or 5),
                    chat_model_config_id=cfg.get("model_config_id"),
                    system_prompt=prompt_instruction,
                )
                out = await execute_chat(db, workspace_id=execution.workspace_id, user_id=0, message=message,
                                         rag_cfg=rag_cfg, chat_model_cfg=chat_cfg, operation="workflow")
                output = {"text": out["answer"], "sources": out.get("citations", []), "trace_id": out.get("trace_id")}
            else:  # pragma: no cover - validated above
                raise ValueError(f"Unsupported node type {ntype}")
            node_results[node["id"]] = {"status": "completed", "type": ntype, "output": output,
                                        "duration_ms": round((time.perf_counter() - start) * 1000, 2)}
            previous = output
            # Assign a copy: SQLAlchemy does not detect in-place JSON dict mutation.
            execution.node_results = dict(node_results)
            await db.commit()
        except Exception as exc:
            node_results[node["id"]] = {"status": "failed", "type": ntype, "error": str(getattr(exc, "message", exc))[:1000],
                                        "duration_ms": round((time.perf_counter() - start) * 1000, 2)}
            execution.node_results = dict(node_results)
            execution.status = "failed"
            execution.error = f"Node '{node['id']}' ({ntype}) failed: {getattr(exc, 'message', exc)}"[:2000]
            execution.finished_at = datetime.now(timezone.utc)
            await db.commit()
            return node_results
    execution.status = "completed"
    execution.finished_at = datetime.now(timezone.utc)
    execution.node_results = dict(node_results)
    await db.commit()
    return node_results


async def process_workflow_job(db: AsyncSession, job: IngestionJob) -> bool:
    job_id = job.id
    execution_id = (job.payload or {}).get("workflow_execution_id")
    job.status = "running"
    job.stage = "executing_workflow"
    job.started_at = datetime.now(timezone.utc)
    await db.commit()
    try:
        execution = (await db.execute(select(WorkflowExecution).where(WorkflowExecution.id == execution_id, WorkflowExecution.workspace_id == job.workspace_id))).scalars().first()
        if execution is None:
            raise ValueError("Workflow execution no longer exists")
        workflow = (await db.execute(select(Workflow).where(Workflow.id == execution.workflow_id, Workflow.workspace_id == job.workspace_id))).scalars().first()
        if workflow is None:
            raise ValueError("Workflow no longer exists")
        execution.status = "running"
        execution.started_at = datetime.now(timezone.utc)
        await db.commit()
        results = await execute_workflow(db, execution, workflow)
        completed = execution.status == "completed"
        job.status = "completed" if completed else "failed"
        job.stage = job.status
        job.progress = 100 if completed else 0
        job.result = {"workflow_execution_id": execution.id, "node_results": results}
        job.error = execution.error
        job.finished_at = datetime.now(timezone.utc)
        await db.commit()
        return completed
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
