"""Deterministic mock adapter — for tests and offline demos ONLY.

Embeddings use token hashing: each token contributes to a fixed-dimension
vector, so lexically related texts score higher. This is deliberately not
semantic embedding and is labeled as such wherever it is selected.
Chat echoes grounded context when the prompt contains retrieved sources so
citation plumbing can be tested end-to-end without real credentials.
"""

from __future__ import annotations

import hashlib
import math
import re
import time

from .base import BaseProviderAdapter, ChatResult, DiscoveredModel, EmbeddingResult, elapsed_ms

MOCK_EMBEDDING_DIM = 64
_TOKEN_RE = re.compile(r"[a-z0-9ঀ-৿]+")


def hashing_embed(texts: list[str], dim: int = MOCK_EMBEDDING_DIM) -> list[list[float]]:
    vectors = []
    for text in texts:
        vec = [0.0] * dim
        for tok in _TOKEN_RE.findall(text.lower()):
            h = hashlib.md5(tok.encode()).digest()
            idx = int.from_bytes(h[:4], "little") % dim
            sign = 1.0 if h[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        vectors.append([v / norm for v in vec])
    return vectors


class MockProviderAdapter(BaseProviderAdapter):
    provider_type = "mock"
    supports_chat = True
    supports_embeddings = True
    supports_model_discovery = True

    async def chat(self, messages, model, *, temperature=None, max_tokens=None) -> ChatResult:
        start = time.perf_counter()
        joined = "\n".join(str(m.get("content", "")) for m in messages)
        last_user = next((str(m.get("content")) for m in reversed(messages) if m.get("role") == "user"), "")
        # Ground in retrieved context when present (citation ids are in the prompt).
        source_lines = [ln for ln in joined.splitlines() if ln.strip().startswith("[")]
        if source_lines:
            text = (
                "Based on the retrieved sources [1], here is a grounded mock answer to: "
                f"{last_user[:200]}"
            )
        else:
            text = f"[mock answer] {last_user[:300]}"
        usage = {"prompt_tokens": len(joined.split()), "completion_tokens": len(text.split()),
                 "total_tokens": len(joined.split()) + len(text.split()), "mock": True}
        return ChatResult(text=text, model=model or "mock-chat", token_usage=usage, latency_ms=elapsed_ms(start))

    async def embed(self, texts, model) -> EmbeddingResult:
        start = time.perf_counter()
        vectors = hashing_embed(texts)
        return EmbeddingResult(vectors=vectors, model=model or "mock-embed", dim=MOCK_EMBEDDING_DIM,
                               token_usage={"total_tokens": sum(len(t.split()) for t in texts), "mock": True},
                               latency_ms=elapsed_ms(start))

    async def rerank(self, query, texts, model):
        q = set(_TOKEN_RE.findall(query.lower()))
        scores = []
        for text in texts:
            toks = set(_TOKEN_RE.findall(text.lower()))
            scores.append((len(q & toks) / len(q)) if q else 0.0)
        return scores

    async def list_models(self) -> list[DiscoveredModel]:
        return [
            DiscoveredModel(model_id="mock-chat", display_name="Mock Chat (deterministic, tests/demo)", capabilities=["chat"]),
            DiscoveredModel(model_id="mock-embed", display_name="Mock Embed (hashing, tests/demo)", capabilities=["embedding"]),
        ]


class LocalEmbeddingAdapter(BaseProviderAdapter):
    """Wraps the existing local sentence-transformers embedding service."""

    provider_type = "local"
    supports_chat = False
    supports_embeddings = True
    supports_model_discovery = False

    async def embed(self, texts, model) -> EmbeddingResult:
        import asyncio
        import time as _time

        start = _time.perf_counter()
        if not texts:
            return EmbeddingResult(vectors=[], model=model, dim=0)
        from app.services.embedding_service import encode_texts

        matrix = await asyncio.to_thread(encode_texts, texts)
        vectors = [[float(x) for x in row] for row in matrix]
        dim = len(vectors[0]) if vectors else 0
        return EmbeddingResult(vectors=vectors, model=model or "local-sentence-transformer", dim=dim,
                               latency_ms=elapsed_ms(start))
