"""Knowledge bases, documents (upload/URL/text), ingestion jobs."""

from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.platform_deps import write_audit
from app.core.rate_limit import limiter
from app.db import get_db
from app.models.platform_models import (
    Document,
    DocumentChunk,
    DocumentVersion,
    IngestionJob,
    KnowledgeBase,
    ModelConfiguration,
)
from app.rag.chunking import STRATEGIES as CHUNK_STRATEGIES
from app.rag.parsing import EXTENSION_MIME, DocumentParseError, extension_of, parse_document
from app.rag.storage import read_bytes, store_bytes
from app.rag.url_fetch import UrlFetchError, fetch_url

from .platform_common import (
    editor_workspace,
    page_meta,
    paginate_params,
    resolve_workspace,
    serialize_document,
    serialize_job,
    serialize_kb,
)

router = APIRouter()


def _max_upload_bytes() -> int:
    try:
        mb = int(os.getenv("KB_MAX_UPLOAD_MB", "25"))
    except ValueError:
        mb = 25
    return max(1, mb) * 1024 * 1024


TRUST_LEVELS = ("community", "expert", "verified", "official")
REVIEW_STATUSES = ("draft", "in_review", "published", "rejected")


def _validate_trust_level(value: str | None) -> str | None:
    if value is None:
        return None
    if value not in TRUST_LEVELS:
        raise HTTPException(status_code=400, detail=f"Unknown trust level '{value}'. Supported: {', '.join(TRUST_LEVELS)}")
    return value


class KBCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    tags: list[str] | None = None
    embedding_model_config_id: str | None = None
    chunking_config: dict | None = None
    crop_tags: list[str] | None = None
    region: str | None = None
    season: str | None = None
    source_authority: str | None = None
    trust_level: str | None = None


class KBUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    embedding_model_config_id: str | None = None
    chunking_config: dict | None = None
    is_archived: bool | None = None
    crop_tags: list[str] | None = None
    region: str | None = None
    season: str | None = None
    source_authority: str | None = None
    trust_level: str | None = None


class DocumentReview(BaseModel):
    review_status: str
    review_note: str | None = Field(default=None, max_length=2000)


class UrlDocumentCreate(BaseModel):
    url: str
    title: str | None = None


class TextDocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    text: str = Field(..., min_length=1)


def _validate_chunking(cfg: dict | None) -> dict:
    cfg = dict(cfg or {})
    strategy = cfg.get("strategy", "recursive")
    if strategy not in CHUNK_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown chunking strategy '{strategy}'. Supported: {', '.join(CHUNK_STRATEGIES)}")
    cfg.setdefault("strategy", "recursive")
    cfg.setdefault("chunk_size", 600)
    cfg.setdefault("overlap", 150)
    try:
        cfg["chunk_size"] = max(50, min(int(cfg["chunk_size"]), 20000))
        cfg["overlap"] = max(0, min(int(cfg["overlap"]), cfg["chunk_size"] // 2))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="chunk_size and overlap must be integers") from None
    return cfg


async def _get_kb(db, workspace_id, kb_id) -> KnowledgeBase:
    kb = (await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.workspace_id == workspace_id))).scalars().first()
    if kb is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return kb


async def _get_doc(db, workspace_id, doc_id) -> Document:
    doc = (await db.execute(select(Document).where(Document.id == doc_id, Document.workspace_id == workspace_id))).scalars().first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


async def _get_job(db, workspace_id, job_id) -> IngestionJob:
    job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id, IngestionJob.workspace_id == workspace_id))).scalars().first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


async def _embedding_model_or_400(db, workspace_id, model_config_id):
    if not model_config_id:
        return None
    m = (await db.execute(select(ModelConfiguration).where(ModelConfiguration.id == model_config_id, ModelConfiguration.workspace_id == workspace_id))).scalars().first()
    if m is None:
        raise HTTPException(status_code=404, detail="Embedding model not found in this workspace")
    if m.role != "embedding":
        raise HTTPException(status_code=400, detail=f"Model '{m.display_name}' has role '{m.role}'; an embedding model is required here")
    return m


async def _kb_stats(db, workspace_id, kb_id) -> dict:
    docs = (await db.execute(select(func.count(Document.id)).where(Document.workspace_id == workspace_id, Document.knowledge_base_id == kb_id))).scalar() or 0
    chunks = (await db.execute(select(func.count(DocumentChunk.id)).where(DocumentChunk.workspace_id == workspace_id, DocumentChunk.knowledge_base_id == kb_id))).scalar() or 0
    failed_jobs = (await db.execute(select(func.count(IngestionJob.id)).where(IngestionJob.workspace_id == workspace_id, IngestionJob.knowledge_base_id == kb_id, IngestionJob.status == "failed"))).scalar() or 0
    ready_docs = (await db.execute(select(func.count(Document.id)).where(Document.workspace_id == workspace_id, Document.knowledge_base_id == kb_id, Document.status == "ready"))).scalar() or 0
    return {"documents": int(docs), "ready_documents": int(ready_docs), "chunks": int(chunks), "failed_jobs": int(failed_jobs)}


async def _chunk_count(db, workspace_id, doc_id) -> int:
    return int((await db.execute(select(func.count(DocumentChunk.id)).where(DocumentChunk.workspace_id == workspace_id, DocumentChunk.document_id == doc_id))).scalar() or 0)


# --- Knowledge bases -----------------------------------------------------------

@router.post("/knowledge-bases", status_code=201)
async def create_kb(body: KBCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    emb = await _embedding_model_or_400(db, ws.id, body.embedding_model_config_id)
    kb = KnowledgeBase(
        workspace_id=ws.id, name=body.name.strip(), description=body.description,
        tags=body.tags or [], chunking_config=_validate_chunking(body.chunking_config),
        embedding_model_config_id=emb.id if emb else None,
        embedding_model_id=emb.model_id if emb else None,
        embedding_dim=emb.embedding_dim if emb else None,
        crop_tags=body.crop_tags or [], region=body.region, season=body.season,
        source_authority=body.source_authority,
        trust_level=_validate_trust_level(body.trust_level) or "community",
    )
    db.add(kb)
    await write_audit(db, workspace_id=ws.id, actor_user_id=user.id, action="kb.create", resource_type="knowledge_base", resource_id=kb.id)
    await db.commit()
    await db.refresh(kb)
    return serialize_kb(kb, await _kb_stats(db, ws.id, kb.id))


@router.get("/knowledge-bases")
async def list_kbs(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db),
                   archived: bool | None = Query(default=None), q: str | None = Query(default=None),
                   page: int = 1, page_size: int = 50):
    ws, _, _ = ws_role
    page, page_size = paginate_params(page, page_size)
    stmt = select(KnowledgeBase).where(KnowledgeBase.workspace_id == ws.id)
    if archived is not None:
        stmt = stmt.where(KnowledgeBase.is_archived.is_(archived))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(KnowledgeBase.name.ilike(like))
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(KnowledgeBase.created_at.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    out = []
    for kb in rows:
        out.append(serialize_kb(kb, await _kb_stats(db, ws.id, kb.id)))
    return {"knowledge_bases": out, **page_meta(int(total), page, page_size)}


@router.get("/knowledge-bases/{kb_id}")
async def get_kb(kb_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    kb = await _get_kb(db, ws.id, kb_id)
    return serialize_kb(kb, await _kb_stats(db, ws.id, kb.id))


@router.get("/knowledge-bases/{kb_id}/intelligence")
async def kb_intelligence(kb_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    """Knowledge-intelligence scan: cross-document contradiction candidates
    + crop/topic coverage gaps for this KB (workspace-isolated, read-only).

    Deterministic analysis over the KB's chunks — see
    app/services/knowledge_intelligence.py. Contradictions are review
    candidates with provenance, never asserted verdicts.
    """
    from app.services.knowledge_intelligence import analyze_knowledge

    ws, _, _ = ws_role
    kb = await _get_kb(db, ws.id, kb_id)
    chunks = list((await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.workspace_id == ws.id, DocumentChunk.knowledge_base_id == kb.id)
        .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
    )).scalars().all())
    doc_ids = {c.document_id for c in chunks}
    titles: dict[str, str] = {}
    if doc_ids:
        rows = (await db.execute(
            select(Document.id, Document.title).where(Document.id.in_(doc_ids))
        )).all()
        titles = {row[0]: row[1] for row in rows}
    payload = [
        {
            "chunk_id": c.id,
            "document_id": c.document_id,
            "document_title": titles.get(c.document_id),
            "text": c.text or "",
            "metadata": c.chunk_metadata or {},
        }
        for c in chunks
    ]
    report = analyze_knowledge(payload, scope_crops=list(kb.crop_tags or []) or None)
    return {"knowledge_base_id": kb.id, "knowledge_base_name": kb.name, **report}


@router.patch("/knowledge-bases/{kb_id}")
async def update_kb(kb_id: str, body: KBUpdate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    kb = await _get_kb(db, ws.id, kb_id)
    data = body.model_dump(exclude_unset=True)
    if "embedding_model_config_id" in data and data["embedding_model_config_id"] is not None:
        emb = await _embedding_model_or_400(db, ws.id, data["embedding_model_config_id"])
        kb.embedding_model_config_id = emb.id
        kb.embedding_model_id = emb.model_id
        if emb.embedding_dim:
            kb.embedding_dim = emb.embedding_dim
        data.pop("embedding_model_config_id")
    if "chunking_config" in data and data["chunking_config"] is not None:
        data["chunking_config"] = _validate_chunking(data["chunking_config"])
    if "trust_level" in data:
        _validate_trust_level(data["trust_level"])
    for key, value in data.items():
        if value is not None:
            setattr(kb, key, value)
    await db.commit()
    await db.refresh(kb)
    return serialize_kb(kb, await _kb_stats(db, ws.id, kb.id))


@router.delete("/knowledge-bases/{kb_id}")
async def delete_kb(kb_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    kb = await _get_kb(db, ws.id, kb_id)
    docs = (await db.execute(select(Document).where(Document.workspace_id == ws.id, Document.knowledge_base_id == kb.id))).scalars().all()
    for doc in docs:
        versions = (await db.execute(select(DocumentVersion).where(DocumentVersion.document_id == doc.id))).scalars().all()
        for v in versions:
            if v.storage_path and os.path.isfile(v.storage_path):
                try:
                    os.remove(v.storage_path)
                except OSError:
                    pass
    await db.execute(delete(DocumentChunk).where(DocumentChunk.workspace_id == ws.id, DocumentChunk.knowledge_base_id == kb.id))
    await db.execute(delete(DocumentVersion).where(DocumentVersion.workspace_id == ws.id, DocumentVersion.document_id.in_([d.id for d in docs] or [""])))
    await db.execute(delete(Document).where(Document.workspace_id == ws.id, Document.knowledge_base_id == kb.id))
    await db.execute(delete(IngestionJob).where(IngestionJob.workspace_id == ws.id, IngestionJob.knowledge_base_id == kb.id))
    await db.delete(kb)
    await db.commit()
    return {"deleted": True}


# --- Documents -----------------------------------------------------------------

async def _create_document_with_bytes(db, ws, kb, *, title, filename, mime_type, source_type, source_url, data: bytes):
    checksum = hashlib.sha256(data).hexdigest()
    existing = (
        await db.execute(
            select(Document).where(
                Document.workspace_id == ws.id, Document.knowledge_base_id == kb.id, Document.checksum == checksum,
            )
        )
    ).scalars().first()
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Identical content already exists in this knowledge base (document {existing.id}, status {existing.status})")
    doc = Document(
        workspace_id=ws.id, knowledge_base_id=kb.id, title=title, filename=filename,
        source_type=source_type, source_url=source_url, mime_type=mime_type,
        size_bytes=len(data), checksum=checksum, status="pending", current_version=1, doc_metadata={},
    )
    db.add(doc)
    await db.flush()
    path = store_bytes(ws.id, doc.id, filename or title, data)
    db.add(DocumentVersion(workspace_id=ws.id, document_id=doc.id, version=1, storage_path=path, checksum=checksum, size_bytes=len(data), mime_type=mime_type))
    await db.flush()
    job = IngestionJob(
        workspace_id=ws.id, knowledge_base_id=kb.id, document_id=doc.id, job_type="ingest",
        idempotency_key=f"ingest:{doc.id}:1:{kb.embedding_model_config_id or 'none'}",
    )
    db.add(job)
    await db.commit()
    await db.refresh(doc)
    await db.refresh(job)
    return doc, job


def _validate_upload(filename: str | None, content_type: str | None, size: int) -> str:
    ext = extension_of(filename, content_type)
    if not ext:
        raise HTTPException(status_code=400, detail="Unsupported file format. Supported: PDF, DOCX, TXT, Markdown, CSV, XLSX, HTML, JSON")
    if size > _max_upload_bytes():
        raise HTTPException(status_code=413, detail=f"File exceeds the {_max_upload_bytes() // (1024 * 1024)}MB upload limit")
    if size == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    return ext


@router.post("/knowledge-bases/{kb_id}/documents/upload", status_code=201)
@limiter.limit("20/minute")
async def upload_document(request: Request, kb_id: str, file: UploadFile = File(...), ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    kb = await _get_kb(db, ws.id, kb_id)
    data = await file.read()
    ext = _validate_upload(file.filename, file.content_type, len(data))
    mime = file.content_type or EXTENSION_MIME.get(ext)
    # Fail fast with a clear message for unparseable inputs before queuing a job.
    try:
        parse_document(data, filename=file.filename, mime_type=mime)
    except DocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    doc, job = await _create_document_with_bytes(
        db, ws, kb, title=file.filename or "Uploaded document", filename=file.filename,
        mime_type=mime, source_type="upload", source_url=None, data=data,
    )
    await write_audit(db, workspace_id=ws.id, actor_user_id=user.id, action="document.upload", resource_type="document", resource_id=doc.id, detail={"filename": file.filename})
    await db.commit()
    return {"document": serialize_document(doc, 0), "job": serialize_job(job)}


@router.post("/knowledge-bases/{kb_id}/documents/text", status_code=201)
async def create_text_document(kb_id: str, body: TextDocumentCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    kb = await _get_kb(db, ws.id, kb_id)
    data = body.text.encode()
    if len(data) > _max_upload_bytes():
        raise HTTPException(status_code=413, detail="Text document too large")
    doc, job = await _create_document_with_bytes(
        db, ws, kb, title=body.title, filename=f"{body.title}.txt", mime_type="text/plain",
        source_type="upload", source_url=None, data=data,
    )
    return {"document": serialize_document(doc, 0), "job": serialize_job(job)}


@router.post("/knowledge-bases/{kb_id}/documents/url", status_code=201)
@limiter.limit("10/minute")
async def create_url_document(request: Request, kb_id: str, body: UrlDocumentCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    kb = await _get_kb(db, ws.id, kb_id)
    try:
        data, content_type = await fetch_url(body.url, max_bytes=_max_upload_bytes())
    except UrlFetchError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    filename_hint = body.url.split("?")[0].rstrip("/").split("/")[-1] or "page.html"
    ext = extension_of(filename_hint, content_type)
    filename = filename_hint if ext else f"page{ext or '.html'}"
    try:
        parse_document(data, filename=filename, mime_type=content_type)
    except DocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    doc, job = await _create_document_with_bytes(
        db, ws, kb, title=body.title or filename_hint, filename=filename, mime_type=content_type,
        source_type="url", source_url=body.url, data=data,
    )
    return {"document": serialize_document(doc, 0), "job": serialize_job(job)}


@router.get("/knowledge-bases/{kb_id}/documents")
async def list_documents(kb_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db),
                         status: str | None = Query(default=None), page: int = 1, page_size: int = 50):
    ws, _, _ = ws_role
    kb = await _get_kb(db, ws.id, kb_id)
    page, page_size = paginate_params(page, page_size)
    stmt = select(Document).where(Document.workspace_id == ws.id, Document.knowledge_base_id == kb.id)
    if status:
        stmt = stmt.where(Document.status == status)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    out = [serialize_document(d, await _chunk_count(db, ws.id, d.id)) for d in rows]
    return {"documents": out, **page_meta(int(total), page, page_size)}


@router.get("/documents/{doc_id}")
async def get_document(doc_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    doc = await _get_doc(db, ws.id, doc_id)
    return serialize_document(doc, await _chunk_count(db, ws.id, doc.id))


@router.get("/documents/{doc_id}/versions")
async def list_versions(doc_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    doc = await _get_doc(db, ws.id, doc_id)
    rows = (await db.execute(select(DocumentVersion).where(DocumentVersion.document_id == doc.id).order_by(DocumentVersion.version.asc()))).scalars().all()
    return {"versions": [
        {"id": v.id, "version": v.version, "checksum": v.checksum, "size_bytes": v.size_bytes,
         "mime_type": v.mime_type, "created_at": v.created_at.isoformat() if v.created_at else None}
        for v in rows
    ]}


@router.post("/documents/{doc_id}/replace", status_code=201)
async def replace_document(doc_id: str, file: UploadFile = File(...), ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = await _get_doc(db, ws.id, doc_id)
    data = await file.read()
    ext = _validate_upload(file.filename, file.content_type, len(data))
    mime = file.content_type or EXTENSION_MIME.get(ext)
    try:
        parse_document(data, filename=file.filename, mime_type=mime)
    except DocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    checksum = hashlib.sha256(data).hexdigest()
    new_version = int(doc.current_version or 1) + 1
    path = store_bytes(ws.id, doc.id, f"v{new_version}-{(file.filename or doc.filename or 'document')}", data)
    kb = await _get_kb(db, ws.id, doc.knowledge_base_id)
    db.add(DocumentVersion(workspace_id=ws.id, document_id=doc.id, version=new_version, storage_path=path, checksum=checksum, size_bytes=len(data), mime_type=mime))
    doc.current_version = new_version
    doc.checksum = checksum
    doc.size_bytes = len(data)
    doc.mime_type = mime
    doc.filename = file.filename
    doc.status = "pending"
    doc.error = None
    job = IngestionJob(
        workspace_id=ws.id, knowledge_base_id=kb.id, document_id=doc.id, job_type="ingest",
        idempotency_key=f"ingest:{doc.id}:{new_version}:{kb.embedding_model_config_id or 'none'}",
    )
    db.add(job)
    await db.commit()
    await db.refresh(doc)
    await db.refresh(job)
    return {"document": serialize_document(doc, await _chunk_count(db, ws.id, doc.id)), "job": serialize_job(job)}


@router.post("/documents/{doc_id}/reindex", status_code=201)
async def reindex_document(doc_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = await _get_doc(db, ws.id, doc_id)
    kb = await _get_kb(db, ws.id, doc.knowledge_base_id)
    job = IngestionJob(
        workspace_id=ws.id, knowledge_base_id=kb.id, document_id=doc.id, job_type="reembed",
        idempotency_key=f"reembed:{doc.id}:{doc.current_version}:{kb.embedding_model_config_id or 'none'}:{os.urandom(4).hex()}",
    )
    db.add(job)
    doc.status = "pending"
    await db.commit()
    await db.refresh(job)
    return {"job": serialize_job(job)}


@router.patch("/documents/{doc_id}/review")
async def review_document(
    doc_id: str,
    body: DocumentReview,
    ws_role=Depends(resolve_workspace),
    db: AsyncSession = Depends(get_db),
):
    """Set a document's review status (draft / in_review / published / rejected).

    Rejected documents stay in the studio but are excluded from farmer
    retrieval, so a bad source can be withdrawn without deleting its history.
    """
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    if body.review_status not in REVIEW_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown review status '{body.review_status}'. Supported: {', '.join(REVIEW_STATUSES)}",
        )
    doc = await _get_doc(db, ws.id, doc_id)
    doc.review_status = body.review_status
    doc.review_note = body.review_note
    doc.reviewed_by = user.id
    doc.reviewed_at = datetime.now(timezone.utc)
    await write_audit(
        db, workspace_id=ws.id, actor_user_id=user.id, action="document.review",
        resource_type="document", resource_id=doc.id,
        detail={"review_status": body.review_status},
    )
    await db.commit()
    await db.refresh(doc)
    return serialize_document(doc, await _chunk_count(db, ws.id, doc.id))


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = await _get_doc(db, ws.id, doc_id)
    versions = (await db.execute(select(DocumentVersion).where(DocumentVersion.document_id == doc.id))).scalars().all()
    for v in versions:
        if v.storage_path and os.path.isfile(v.storage_path):
            try:
                os.remove(v.storage_path)
            except OSError:
                pass
    await db.execute(delete(DocumentChunk).where(DocumentChunk.workspace_id == ws.id, DocumentChunk.document_id == doc.id))
    await db.execute(delete(DocumentVersion).where(DocumentVersion.document_id == doc.id))
    await db.execute(delete(IngestionJob).where(IngestionJob.workspace_id == ws.id, IngestionJob.document_id == doc.id))
    await db.delete(doc)
    await db.commit()
    return {"deleted": True}


# --- Ingestion jobs --------------------------------------------------------------

@router.get("/ingestion-jobs")
async def list_jobs(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db),
                    status: str | None = Query(default=None), knowledge_base_id: str | None = Query(default=None),
                    page: int = 1, page_size: int = 50):
    ws, _, _ = ws_role
    page, page_size = paginate_params(page, page_size)
    stmt = select(IngestionJob).where(IngestionJob.workspace_id == ws.id)
    if status:
        stmt = stmt.where(IngestionJob.status == status)
    if knowledge_base_id:
        stmt = stmt.where(IngestionJob.knowledge_base_id == knowledge_base_id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(stmt.order_by(IngestionJob.created_at.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return {"jobs": [serialize_job(j) for j in rows], **page_meta(int(total), page, page_size)}


@router.get("/ingestion-jobs/{job_id}")
async def get_job(job_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    return serialize_job(await _get_job(db, ws.id, job_id))


@router.post("/ingestion-jobs/{job_id}/retry")
async def retry_job(job_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    job = await _get_job(db, ws.id, job_id)
    if job.status != "failed":
        raise HTTPException(status_code=400, detail=f"Only failed jobs can be retried (current status: {job.status})")
    job.status = "pending"
    job.stage = "retry_requested"
    job.progress = 0
    job.attempts = 0
    job.error = None
    job.finished_at = None
    if job.document_id:
        doc = (await db.execute(select(Document).where(Document.id == job.document_id, Document.workspace_id == ws.id))).scalars().first()
        if doc is not None:
            doc.status = "pending"
            doc.error = None
    await db.commit()
    await db.refresh(job)
    return serialize_job(job)


@router.post("/ingestion-jobs/{job_id}/cancel")
async def cancel_job(job_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    job = await _get_job(db, ws.id, job_id)
    if job.status != "pending":
        raise HTTPException(status_code=400, detail="Only pending jobs can be cancelled")
    job.status = "failed"
    job.stage = "cancelled"
    job.error = "Cancelled by user"
    await db.commit()
    await db.refresh(job)
    return serialize_job(job)
