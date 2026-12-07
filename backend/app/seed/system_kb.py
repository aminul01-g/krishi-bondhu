"""Seed the system knowledge base from the curated starter corpus.

The corpus docs become real Documents/Chunks in a system workspace so the
farmer orchestrator can retrieve them through the same RAG service as user
KBs (BM25/keyword; embeddings are left unset rather than computed with a
heavy local model at boot).
"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.intelligence.knowledge_corpus import CORPUS
from app.models.platform_models import SYSTEM_WORKSPACE_ID, Document, DocumentChunk, KnowledgeBase, Workspace
from app.rag.chunking import chunk_text

logger = logging.getLogger("system_kb")

SYSTEM_KB_NAME = "Krishi Bondhu System Knowledge"


async def ensure_system_knowledge_base(db: AsyncSession) -> KnowledgeBase:
    ws = (await db.execute(select(Workspace).where(Workspace.id == SYSTEM_WORKSPACE_ID))).scalars().first()
    if ws is None:
        ws = Workspace(id=SYSTEM_WORKSPACE_ID, name="Krishi Bondhu System", owner_id=None, settings={"system": True})
        db.add(ws)
        await db.flush()
    kb = (await db.execute(select(KnowledgeBase).where(KnowledgeBase.workspace_id == SYSTEM_WORKSPACE_ID, KnowledgeBase.is_system.is_(True)))).scalars().first()
    if kb is None:
        kb = KnowledgeBase(
            workspace_id=SYSTEM_WORKSPACE_ID, name=SYSTEM_KB_NAME,
            description="Curated bilingual starter corpus (rice calendars, pests, fertilizer, schemes). Seeded from the built-in corpus.",
            tags=["system", "agriculture", "bangladesh"], is_system=True,
            chunking_config={"strategy": "recursive", "chunk_size": 1000, "overlap": 150},
        )
        db.add(kb)
        await db.flush()
    existing_titles = {
        d.title
        for d in (await db.execute(select(Document).where(Document.workspace_id == SYSTEM_WORKSPACE_ID, Document.knowledge_base_id == kb.id))).scalars().all()
    }
    for doc_spec in CORPUS:
        if doc_spec.title in existing_titles:
            continue
        doc = Document(
            workspace_id=SYSTEM_WORKSPACE_ID, knowledge_base_id=kb.id, title=doc_spec.title,
            filename=f"{doc_spec.id}.txt", source_type="seed", source_url=doc_spec.url,
            mime_type="text/plain", size_bytes=len(doc_spec.text.encode()), status="ready",
            current_version=1, doc_metadata={"category": doc_spec.category, "tags": doc_spec.tags or [], "seed_id": doc_spec.id},
        )
        db.add(doc)
        await db.flush()
        for idx, piece in enumerate(chunk_text(doc_spec.text, strategy="recursive", chunk_size=1000, overlap=150)):
            db.add(DocumentChunk(
                workspace_id=SYSTEM_WORKSPACE_ID, knowledge_base_id=kb.id, document_id=doc.id,
                document_version=1, chunk_index=idx, text=piece, search_text=piece.lower(),
                chunk_metadata={"category": doc_spec.category, "tags": doc_spec.tags or [], "seed_id": doc_spec.id, "url": doc_spec.url},
                embedding_json=None, embedding_model=None,
            ))
    await db.commit()
    await db.refresh(kb)
    return kb
