"""Shared helpers for platform (studio) routers: workspace resolution from
header/path, pagination, and serializers that never leak secrets."""

from __future__ import annotations

from datetime import datetime

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.platform_deps import get_workspace
from app.db import get_db
from app.models.db_models import User
from app.models.platform_models import Workspace


def _iso(value) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return None


async def resolve_workspace(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    min_role: str = "viewer",
) -> tuple[Workspace, str, User]:
    """Workspace from path param {workspace_id} if present, else X-Workspace-Id
    header, else the user's default workspace. Returns (workspace, role, user)."""
    workspace_id = None
    if request.path_params.get("workspace_id"):
        workspace_id = request.path_params["workspace_id"]
    if not workspace_id:
        workspace_id = request.headers.get("x-workspace-id") or None
    ws, role = await get_workspace(db, user, workspace_id, min_role=min_role)
    return ws, role, user


def editor_workspace(request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return resolve_workspace(request, db, user, min_role="editor")


def owner_workspace(request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return resolve_workspace(request, db, user, min_role="owner")


def paginate_params(page: int = 1, page_size: int = 50) -> tuple[int, int]:
    return max(1, page), max(1, min(page_size, 200))


def page_meta(total: int, page: int, page_size: int) -> dict:
    return {"total": total, "page": page, "page_size": page_size, "pages": (total + page_size - 1) // page_size if page_size else 0}


def serialize_workspace(ws, role: str | None = None) -> dict:
    return {
        "id": ws.id, "name": ws.name, "owner_id": ws.owner_id,
        "role": role, "settings": ws.settings or {},
        "created_at": _iso(ws.created_at), "updated_at": _iso(ws.updated_at),
    }


def serialize_provider(conn) -> dict:
    # NEVER includes encrypted_api_key or plaintext secrets.
    return {
        "id": conn.id,
        "workspace_id": conn.workspace_id,
        "name": conn.name,
        "provider_type": conn.provider_type,
        "base_url": conn.base_url,
        "has_api_key": bool(conn.encrypted_api_key),
        "api_key_hint": conn.api_key_hint,
        "is_enabled": bool(conn.is_enabled),
        "is_default": bool(conn.is_default),
        "last_test_status": conn.last_test_status,
        "last_test_message": conn.last_test_message,
        "last_test_at": _iso(conn.last_test_at),
        "created_at": _iso(conn.created_at),
        "updated_at": _iso(conn.updated_at),
    }


def serialize_model(m) -> dict:
    return {
        "id": m.id, "workspace_id": m.workspace_id,
        "provider_connection_id": m.provider_connection_id,
        "provider_type": m.provider_type,
        "display_name": m.display_name, "model_id": m.model_id,
        "role": m.role, "capabilities": m.capabilities or [],
        "context_limit": m.context_limit, "max_output_tokens": m.max_output_tokens,
        "temperature": m.temperature, "embedding_dim": m.embedding_dim,
        "input_price_per_1m": m.input_price_per_1m, "output_price_per_1m": m.output_price_per_1m,
        "is_default": bool(m.is_default), "is_enabled": bool(m.is_enabled),
        "created_at": _iso(m.created_at), "updated_at": _iso(m.updated_at),
    }


def serialize_kb(kb, stats: dict | None = None) -> dict:
    out = {
        "id": kb.id, "workspace_id": kb.workspace_id, "name": kb.name,
        "description": kb.description, "tags": kb.tags or [],
        "embedding_model_config_id": kb.embedding_model_config_id,
        "embedding_model_id": kb.embedding_model_id, "embedding_dim": kb.embedding_dim,
        "chunking_config": kb.chunking_config or {},
        "is_archived": bool(kb.is_archived), "is_system": bool(kb.is_system),
        "crop_tags": kb.crop_tags or [], "region": kb.region, "season": kb.season,
        "source_authority": kb.source_authority, "trust_level": kb.trust_level or "community",
        "created_at": _iso(kb.created_at), "updated_at": _iso(kb.updated_at),
    }
    if stats:
        out["stats"] = stats
    return out


def serialize_document(doc, chunk_count: int | None = None) -> dict:
    return {
        "id": doc.id, "workspace_id": doc.workspace_id, "knowledge_base_id": doc.knowledge_base_id,
        "title": doc.title, "filename": doc.filename, "source_type": doc.source_type,
        "source_url": doc.source_url, "mime_type": doc.mime_type, "size_bytes": doc.size_bytes,
        "checksum": doc.checksum, "status": doc.status, "error": doc.error,
        "current_version": doc.current_version, "metadata": doc.doc_metadata or {},
        "chunk_count": chunk_count,
        "review_status": doc.review_status or "published",
        "reviewed_by": doc.reviewed_by, "reviewed_at": _iso(doc.reviewed_at),
        "review_note": doc.review_note,
        "created_at": _iso(doc.created_at), "updated_at": _iso(doc.updated_at),
    }


def serialize_job(job) -> dict:
    return {
        "id": job.id, "workspace_id": job.workspace_id, "knowledge_base_id": job.knowledge_base_id,
        "document_id": job.document_id, "job_type": job.job_type, "status": job.status,
        "stage": job.stage, "progress": job.progress, "attempts": job.attempts,
        "max_attempts": job.max_attempts, "error": job.error, "result": job.result,
        "payload": job.payload or {},
        "created_at": _iso(job.created_at), "updated_at": _iso(job.updated_at),
        "started_at": _iso(job.started_at), "finished_at": _iso(job.finished_at),
    }


def serialize_rag_config(cfg) -> dict:
    return {
        "id": cfg.id, "workspace_id": cfg.workspace_id, "name": cfg.name,
        "knowledge_base_ids": cfg.knowledge_base_ids or [],
        "chat_model_config_id": cfg.chat_model_config_id,
        "embedding_model_config_id": cfg.embedding_model_config_id,
        "reranker_model_config_id": cfg.reranker_model_config_id,
        "retrieval_method": cfg.retrieval_method, "top_k": cfg.top_k,
        "similarity_threshold": cfg.similarity_threshold,
        "system_prompt": cfg.system_prompt, "temperature": cfg.temperature,
        "max_tokens": cfg.max_tokens, "query_rewriting": bool(cfg.query_rewriting),
        "enabled": bool(cfg.enabled),
        "created_at": _iso(cfg.created_at), "updated_at": _iso(cfg.updated_at),
    }


def serialize_agent(a) -> dict:
    return {
        "id": a.id, "workspace_id": a.workspace_id, "name": a.name, "description": a.description,
        "system_prompt": a.system_prompt, "provider_connection_id": a.provider_connection_id,
        "model_config_id": a.model_config_id, "knowledge_base_ids": a.knowledge_base_ids or [],
        "tool_names": a.tool_names or [], "language": a.language,
        "temperature": a.temperature, "max_tokens": a.max_tokens, "is_enabled": bool(a.is_enabled),
        "created_at": _iso(a.created_at), "updated_at": _iso(a.updated_at),
    }
