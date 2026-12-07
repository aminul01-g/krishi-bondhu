"""Retrieval over persisted document chunks.

Strategies: dense (cosine over stored embeddings), BM25 (real BM25 scoring
computed over chunk search text — portable across SQLite/Postgres; on
Postgres the same scores are computed in app code over the workspace's chunk
set, which is honest about scale), keyword (token-overlap fallback, used
when chunks have no embeddings), hybrid (reciprocal-rank fusion of dense
and BM25). Scores returned are the real computed values; nothing is invented.

Vector note: on Postgres, chunk embeddings are also mirrored into the
pgvector column (see ingestion). Search uses the canonical JSON embeddings
so SQLite dev and Postgres prod return identical rankings for the same data.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform_models import Document, DocumentChunk

_TOKEN_RE = re.compile(r"[a-z0-9ঀ-৿]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall((text or "").lower())


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def bm25_scores(query_tokens: list[str], docs_tokens: list[list[str]], *, k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Standard BM25 (Okapi) scores for a tokenized query over tokenized docs."""
    if not docs_tokens:
        return []
    n_docs = len(docs_tokens)
    avg_len = sum(len(d) for d in docs_tokens) / max(1, n_docs) or 1.0
    doc_freq: Counter = Counter()
    for doc in docs_tokens:
        for tok in set(doc):
            doc_freq[tok] += 1
    scores: list[float] = []
    for doc in docs_tokens:
        if not doc:
            scores.append(0.0)
            continue
        tf = Counter(doc)
        dl = len(doc)
        score = 0.0
        for tok in set(query_tokens):
            freq = tf.get(tok, 0)
            if not freq:
                continue
            df = doc_freq.get(tok, 0)
            idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
            denom = freq + k1 * (1 - b + b * dl / avg_len)
            score += idf * (freq * (k1 + 1)) / denom
        scores.append(score)
    return scores


def _rrf(rankings: list[list[int]], k: int = 60) -> dict[int, float]:
    fused: Counter = Counter()
    for ranking in rankings:
        for rank, idx in enumerate(ranking):
            fused[idx] += 1.0 / (k + rank + 1)
    return dict(fused)


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str | None
    document_title: str | None
    knowledge_base_id: str
    text: str
    score: float
    method: str
    dense_score: float | None = None
    bm25_score: float | None = None
    rerank_score: float | None = None
    metadata: dict | None = None

    def to_citation(self, index: int) -> dict:
        return {
            "index": index,
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "knowledge_base_id": self.knowledge_base_id,
            "score": round(self.score, 6),
            "dense_score": round(self.dense_score, 6) if self.dense_score is not None else None,
            "bm25_score": round(self.bm25_score, 6) if self.bm25_score is not None else None,
            "rerank_score": round(self.rerank_score, 6) if self.rerank_score is not None else None,
            "method": self.method,
            "snippet": (self.text or "")[:400],
            "metadata": self.metadata or {},
        }


async def _load_chunks(db: AsyncSession, workspace_id: str, kb_ids: list[str],
                       metadata_filter: dict | None) -> tuple[list[DocumentChunk], dict[str, str]]:
    stmt = (
        select(DocumentChunk)
        .where(DocumentChunk.workspace_id == workspace_id, DocumentChunk.knowledge_base_id.in_(kb_ids))
        .order_by(DocumentChunk.knowledge_base_id, DocumentChunk.document_id, DocumentChunk.chunk_index)
    )
    chunks = list((await db.execute(stmt)).scalars().all())
    if metadata_filter:
        def _matches(chunk: DocumentChunk) -> bool:
            meta = chunk.chunk_metadata or {}
            return all(meta.get(k) == v for k, v in metadata_filter.items())

        chunks = [c for c in chunks if _matches(c)]
    doc_ids = {c.document_id for c in chunks}
    titles: dict[str, str] = {}
    if doc_ids:
        rows = (
            await db.execute(
                select(Document.id, Document.title, Document.review_status).where(Document.id.in_(doc_ids))
            )
        ).all()
        rejected = {row[0] for row in rows if row[2] == "rejected"}
        titles = {row[0]: row[1] for row in rows}
        # A rejected document is withdrawn from retrieval (it stays visible in
        # the studio with its history intact).
        if rejected:
            chunks = [c for c in chunks if c.document_id not in rejected]
    return chunks, titles


async def retrieve_chunks(
    db: AsyncSession,
    *,
    workspace_id: str,
    knowledge_base_ids: list[str],
    query: str,
    method: str = "hybrid",
    top_k: int = 5,
    similarity_threshold: float | None = None,
    query_embedding: list[float] | None = None,
    metadata_filter: dict | None = None,
) -> list[RetrievedChunk]:
    method = (method or "hybrid").lower()
    if method not in ("dense", "bm25", "hybrid", "keyword"):
        raise ValueError(f"Unknown retrieval method '{method}'")
    if not knowledge_base_ids:
        return []
    chunks, titles = await _load_chunks(db, workspace_id, knowledge_base_ids, metadata_filter)
    if not chunks:
        return []

    q_tokens = tokenize(query)
    docs_tokens = [tokenize(c.search_text or c.text) for c in chunks]
    bm25 = bm25_scores(q_tokens, docs_tokens) if q_tokens else [0.0] * len(chunks)

    dense: list[float | None] = [None] * len(chunks)
    if query_embedding is not None:
        for i, chunk in enumerate(chunks):
            emb = getattr(chunk, "embedding_json", None)
            if isinstance(emb, list) and emb:
                try:
                    dense[i] = _cosine([float(x) for x in emb], query_embedding)
                except (TypeError, ValueError):
                    dense[i] = None

    results: list[RetrievedChunk] = []

    def _make(i: int, score: float, used_method: str) -> RetrievedChunk:
        c = chunks[i]
        return RetrievedChunk(
            chunk_id=c.id,
            document_id=c.document_id,
            document_title=titles.get(c.document_id),
            knowledge_base_id=c.knowledge_base_id,
            text=c.text,
            score=float(score),
            method=used_method,
            dense_score=dense[i],
            bm25_score=round(bm25[i], 6) if bm25 else None,
            metadata=c.chunk_metadata or {},
        )

    if method == "dense":
        if query_embedding is None:
            raise ValueError("Dense retrieval requires a query embedding (configure an embedding model)")
        scored = [(dense[i], i) for i in range(len(chunks)) if dense[i] is not None]
        scored.sort(key=lambda x: -x[0])
        results = [_make(i, s, "dense") for s, i in scored[:top_k]]
        if similarity_threshold is not None:
            results = [r for r in results if r.score >= similarity_threshold]
        return results

    if method == "bm25":
        order = sorted(range(len(chunks)), key=lambda i: -bm25[i])
        results = [_make(i, bm25[i], "bm25") for i in order[:top_k] if bm25[i] > 0]
        if similarity_threshold is not None:
            results = [r for r in results if r.score >= similarity_threshold]
        return results

    if method == "keyword":
        q_set = set(q_tokens)
        scored_pairs: list[tuple[float, int]] = []
        for i, toks in enumerate(docs_tokens):
            overlap = (len(q_set & set(toks)) / len(q_set)) if q_set else 0.0
            scored_pairs.append((overlap, i))
        scored_pairs.sort(key=lambda x: -x[0])
        return [_make(i, s, "keyword") for s, i in scored_pairs[:top_k] if s > 0]

    # hybrid: rank fusion of dense (when embeddings available) + BM25
    rankings: list[list[int]] = []
    if query_embedding is not None and any(d is not None for d in dense):
        dense_order = sorted(
            [i for i in range(len(chunks)) if dense[i] is not None],
            key=lambda i: -(dense[i] or 0.0),
        )
        rankings.append(dense_order)
    if q_tokens:
        bm25_order = sorted(range(len(chunks)), key=lambda i: -bm25[i])
        rankings.append([i for i in bm25_order if bm25[i] > 0])
    if not rankings:
        return []
    fused = _rrf(rankings)
    ordered = sorted(fused.items(), key=lambda kv: -kv[1])[:top_k]
    results = [_make(i, s, "hybrid") for i, s in ordered]
    if similarity_threshold is not None:
        # Threshold applies to the dense component for hybrid; chunks without a
        # dense score are kept only if they came from BM25 ranking above.
        kept = []
        for r in results:
            if r.dense_score is None or r.dense_score >= similarity_threshold:
                kept.append(r)
        results = kept
    return results


def build_context(retrieved: list[RetrievedChunk]) -> str:
    lines: list[str] = []
    for i, r in enumerate(retrieved, 1):
        title = r.document_title or "Untitled document"
        lines.append(f"[{i}] {title}:\n{r.text}")
    return "\n\n".join(lines)
