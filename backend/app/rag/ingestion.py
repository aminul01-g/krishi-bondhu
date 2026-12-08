"""Asynchronous document ingestion pipeline.

Upload bytes (already stored by the API layer) -> parse -> clean -> chunk ->
embed -> index. Each stage updates the IngestionJob row (stage + progress) so
the UI shows real backend status. Re-processing a document replaces its chunks
atomically (delete + insert in one transaction). Failures record the error on
the job/document and retry up to ``max_attempts`` (re-queued as ``pending``).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform_models import Document, DocumentChunk, DocumentVersion, IngestionJob, KnowledgeBase
from app.providers.base import ProviderError

from .chunking import chunk_text, normalize_whitespace
from .parsing import DocumentParseError, parse_document
from .resolver import get_model_config, resolve_adapter
from .storage import read_bytes

logger = logging.getLogger("ingestion")

MAX_VECTOR_DIM = 3072
EMBED_BATCH = 32


async def _set_job(db: AsyncSession, job: IngestionJob, **fields) -> None:
    for key, value in fields.items():
        setattr(job, key, value)
    await db.commit()


async def delete_document_chunks(db: AsyncSession, workspace_id: str, document_id: str) -> int:
    result = await db.execute(
        delete(DocumentChunk).where(
            DocumentChunk.workspace_id == workspace_id,
            DocumentChunk.document_id == document_id,
        )
    )
    await db.commit()
    return int(result.rowcount or 0)


async def _mirror_pgvector(db: AsyncSession, chunks: list[DocumentChunk]) -> None:
    """Best-effort raw-SQL mirror into the pgvector column (Postgres only).

    Canonical embeddings live in ``embedding_json``; this mirrors a
    zero-padded copy into the optional ``embedding_vector`` column when the
    migration-created column exists. Failures never fail ingestion.
    """
    try:
        dialect = db.bind.dialect.name if db.bind is not None else ""
    except Exception:
        return
    if dialect != "postgresql":
        return
    try:
        for chunk in chunks:
            emb = chunk.embedding_json
            if not isinstance(emb, list) or not emb:
                continue
            if len(emb) > MAX_VECTOR_DIM:
                logger.warning("Embedding dim %s exceeds pgvector mirror width; skipping mirror", len(emb))
                continue
            padded = list(emb) + [0.0] * (MAX_VECTOR_DIM - len(emb)) if len(emb) < MAX_VECTOR_DIM else list(emb)
            vec_str = "[" + ",".join(repr(float(x)) for x in padded) + "]"
            await db.execute(
                text("UPDATE document_chunks SET embedding_vector = CAST(:v AS vector(3072)) WHERE id = :id"),
                {"v": vec_str, "id": chunk.id},
            )
        await db.commit()
    except Exception as exc:  # pragma: no cover - PG-only path (column may not exist pre-migration)
        await db.rollback()
        logger.warning("pgvector mirror failed (canonical embeddings unaffected): %s", exc.__class__.__name__)


async def process_ingestion_job(db: AsyncSession, job: IngestionJob) -> bool:
    """Process one ingest/reembed job. Returns True when completed."""
    job_id = job.id
    now = datetime.now(timezone.utc)
    job.status = "running"
    job.stage = "starting"
    job.progress = 0
    job.started_at = now
    job.error = None
    await db.commit()

    doc: Document | None = None
    try:
        if not job.document_id:
            raise ValueError("Job has no document")
        doc = (await db.execute(select(Document).where(Document.id == job.document_id, Document.workspace_id == job.workspace_id))).scalars().first()
        if doc is None:
            raise ValueError("Document no longer exists")
        kb = (await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == doc.knowledge_base_id, KnowledgeBase.workspace_id == job.workspace_id))).scalars().first()
        if kb is None:
            raise ValueError("Knowledge base no longer exists")

        doc.status = "processing"
        doc.error = None
        await _set_job(db, job, stage="loading", progress=5)
        await db.commit()

        version = (
            await db.execute(
                select(DocumentVersion)
                .where(DocumentVersion.document_id == doc.id, DocumentVersion.version == doc.current_version)
            )
        ).scalars().first()
        data = read_bytes(version.storage_path) if version else None
        if data is None:
            # Seed/text documents may carry their text in the job payload.
            payload_text = (job.payload or {}).get("text")
            if payload_text:
                data = str(payload_text).encode()
            else:
                raise ValueError("Stored document bytes are missing; re-upload the document")
        filename = doc.filename or doc.title
        mime = (version.mime_type if version else None) or doc.mime_type

        await _set_job(db, job, stage="parsing", progress=20)
        try:
            raw_text = parse_document(data, filename=filename, mime_type=mime)
        except DocumentParseError:
            raise
        clean = normalize_whitespace(raw_text)
        if not clean:
            raise DocumentParseError("Document contained no usable text after parsing/cleaning")

        cfg = kb.chunking_config or {}
        chunks_text = chunk_text(
            clean,
            strategy=cfg.get("strategy", "recursive"),
            chunk_size=int(cfg.get("chunk_size") or 1000),
            overlap=int(cfg.get("overlap") or 150),
        )
        if not chunks_text:
            raise DocumentParseError("Document produced no chunks")
        await _set_job(db, job, stage="chunking", progress=40, result={"chunk_count": len(chunks_text)})

        # --- embedding (optional: BM25/keyword retrieval works without it) ---
        embeddings: list[list[float]] | None = None
        embedding_model_name: str | None = None
        embedding_dim: int | None = None
        token_usage_total = 0
        model_cfg = await get_model_config(db, job.workspace_id, kb.embedding_model_config_id)
        if model_cfg is None and (job.payload or {}).get("embedding_model_config_id"):
            model_cfg = await get_model_config(db, job.workspace_id, job.payload["embedding_model_config_id"])
        if model_cfg is not None:
            await _set_job(db, job, stage="embedding", progress=55)
            adapter, model_id = await resolve_adapter(db, job.workspace_id, model_cfg)
            if not getattr(adapter, "supports_embeddings", False):
                raise ProviderError(
                    f"Model '{model_cfg.display_name}' cannot embed text. Configure an embedding model for this knowledge base."
                )
            embeddings = []
            for start in range(0, len(chunks_text), EMBED_BATCH):
                batch = chunks_text[start:start + EMBED_BATCH]
                result = await adapter.embed(batch, model_id)
                if len(result.vectors) != len(batch):
                    raise ProviderError("Embedding provider returned a different number of vectors than requested")
                embeddings.extend(result.vectors)
                if isinstance(result.token_usage, dict) and isinstance(result.token_usage.get("total_tokens"), (int, float)):
                    token_usage_total += int(result.token_usage["total_tokens"])
                await _set_job(db, job, progress=55 + int(30 * (start + len(batch)) / len(chunks_text)))
            if embeddings:
                embedding_dim = len(embeddings[0])
                if embedding_dim == 0:
                    raise ProviderError("Embedding provider returned empty vectors")
                if any(len(v) != embedding_dim for v in embeddings):
                    raise ProviderError("Embedding provider returned inconsistent vector dimensions")
                if kb.embedding_dim is not None and kb.embedding_dim != embedding_dim:
                    raise ProviderError(
                        f"Embedding dimension mismatch: knowledge base uses dim {kb.embedding_dim}, model produced {embedding_dim}. "
                        "Re-embed with a consistent model or create a new knowledge base."
                    )
                embedding_model_name = model_id
                if kb.embedding_dim is None:
                    kb.embedding_dim = embedding_dim
                    kb.embedding_model_id = model_id
                    if not kb.embedding_model_config_id:
                        kb.embedding_model_config_id = model_cfg.id
                    await db.commit()
        else:
            await _set_job(db, job, stage="indexing (no embedding model configured — BM25/keyword only)", progress=70)

        await _set_job(db, job, stage="indexing", progress=85)
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.workspace_id == job.workspace_id,
                DocumentChunk.document_id == doc.id,
            )
        )
        chunk_rows: list[DocumentChunk] = []
        for idx, chunk_str in enumerate(chunks_text):
            row = DocumentChunk(
                workspace_id=job.workspace_id,
                knowledge_base_id=kb.id,
                document_id=doc.id,
                document_version=doc.current_version,
                chunk_index=idx,
                text=chunk_str,
                search_text=chunk_str.lower(),
                chunk_metadata={
                    "filename": doc.filename,
                    "source_type": doc.source_type,
                    "source_url": doc.source_url,
                    "document_version": doc.current_version,
                    "embedding_model": embedding_model_name,
                },
                embedding_json=(embeddings[idx] if embeddings else None),
                embedding_dim=embedding_dim,
                embedding_model=embedding_model_name,
                token_count=max(1, len(chunk_str.split())),  # whitespace estimate, labeled as such in UI
            )
            db.add(row)
            chunk_rows.append(row)
        await db.commit()
        for row in chunk_rows:
            await db.refresh(row)
        await _mirror_pgvector(db, chunk_rows)

        doc.status = "ready"
        doc.error = None
        result_payload = {
            "chunk_count": len(chunks_text),
            "embedding_dim": embedding_dim,
            "embedding_model": embedding_model_name,
            "embedding_tokens_reported": token_usage_total or None,
            "characters": len(clean),
        }
        job.status = "completed"
        job.stage = "completed"
        job.progress = 100
        job.result = result_payload
        job.error = None
        job.finished_at = datetime.now(timezone.utc)
        await db.commit()
        return True
    except Exception as exc:
        await db.rollback()
        # Re-fetch after rollback (async sessions expire instances on rollback).
        job = (await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().first()
        if job is None:  # pragma: no cover - job deleted mid-flight
            return False
        job.attempts = (job.attempts or 0) + 1
        job.error = f"{exc.__class__.__name__}: {exc}"[:2000]
        if job.attempts < (job.max_attempts or 1):
            job.status = "pending"
            job.stage = "retry_scheduled"
            job.progress = 0
        else:
            job.status = "failed"
            job.stage = "failed"
            job.finished_at = datetime.now(timezone.utc)
            if job.document_id:
                doc = (await db.execute(select(Document).where(Document.id == job.document_id))).scalars().first()
                if doc is not None:
                    doc.status = "failed"
                    doc.error = job.error
        await db.commit()
        logger.warning("Ingestion job %s failed (attempt %s): %s", job.id, job.attempts, job.error)
        return False
