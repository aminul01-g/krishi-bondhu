"""Hugging Face adapter: OpenAI-compatible router for chat, feature-extraction
pipeline for embeddings. Model discovery is manual (no cheap listing endpoint
is relied on), so test_connection probes the chat/embedding endpoint shape
via list_models fallback in the factory tests instead of pretending."""

from __future__ import annotations

import time

import httpx

from .base import BaseProviderAdapter, ChatResult, EmbeddingResult, ProviderError, elapsed_ms


class HuggingFaceAdapter(BaseProviderAdapter):
    provider_type = "huggingface"
    supports_chat = True
    supports_embeddings = True
    supports_model_discovery = False

    def __init__(self, *, api_key=None, base_url=None, timeout=60.0):
        super().__init__(api_key=api_key, timeout=timeout)
        self.router_base = (base_url or "https://router.huggingface.co/v1").strip().rstrip("/")

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    async def chat(self, messages, model, *, temperature=None, max_tokens=None) -> ChatResult:
        start = time.perf_counter()
        payload: dict = {"model": model, "messages": messages}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.post(f"{self.router_base}/chat/completions", headers=self._headers(), json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Hugging Face chat failed with HTTP {exc.response.status_code}: {exc.response.text[:300]}", status=exc.response.status_code) from None
        except httpx.HTTPError as exc:
            raise ProviderError(f"Hugging Face chat could not reach the provider endpoint ({exc.__class__.__name__})") from None
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Hugging Face chat returned an unexpected response shape")
        return ChatResult(text=text or "", model=model, token_usage=data.get("usage") or None, latency_ms=elapsed_ms(start))

    async def embed(self, texts, model) -> EmbeddingResult:
        if not texts:
            return EmbeddingResult(vectors=[], model=model, dim=0)
        start = time.perf_counter()
        vectors: list[list[float]] = []
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                for text in texts:
                    resp = await client.post(
                        f"https://api-inference.huggingface.co/pipeline/feature-extraction/{model}",
                        headers=self._headers(), json={"inputs": text})
                    resp.raise_for_status()
                    data = resp.json()
                    # feature-extraction may return [..] or [[..],[..]] depending on pooling
                    if isinstance(data, list) and data and isinstance(data[0], list):
                        vec = data[0]
                    elif isinstance(data, list):
                        vec = data
                    else:
                        raise ProviderError("Hugging Face embedding returned an unexpected response shape")
                    vectors.append([float(x) for x in vec])
        except ProviderError:
            raise
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Hugging Face embedding failed with HTTP {exc.response.status_code}: {exc.response.text[:300]}", status=exc.response.status_code) from None
        except httpx.HTTPError as exc:
            raise ProviderError(f"Hugging Face embedding could not reach the provider endpoint ({exc.__class__.__name__})") from None
        dim = len(vectors[0]) if vectors else 0
        return EmbeddingResult(vectors=vectors, model=model, dim=dim, latency_ms=elapsed_ms(start))
