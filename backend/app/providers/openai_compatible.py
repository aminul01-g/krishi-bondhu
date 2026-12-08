"""OpenAI-compatible adapter — covers OpenAI, OpenRouter, Groq, Ollama,
vLLM and any custom Chat Completions / Embeddings endpoint."""

from __future__ import annotations

import httpx

from .base import (
    AdapterCapabilityError,
    BaseProviderAdapter,
    ChatResult,
    DiscoveredModel,
    EmbeddingResult,
    ProviderError,
    elapsed_ms,
)


def _safe_error(prefix: str, exc: Exception) -> ProviderError:
    if isinstance(exc, httpx.HTTPStatusError):
        body = exc.response.text[:300] if exc.response is not None else ""
        return ProviderError(f"{prefix} failed with HTTP {exc.response.status_code}: {body}", status=exc.response.status_code)
    if isinstance(exc, httpx.HTTPError):
        return ProviderError(f"{prefix} could not reach the provider endpoint ({exc.__class__.__name__})")
    return ProviderError(f"{prefix} failed: {exc}")


class OpenAICompatibleAdapter(BaseProviderAdapter):
    provider_type = "openai_compatible"
    supports_chat = True
    supports_embeddings = True
    supports_streaming = True
    supports_model_discovery = True
    supports_vision = True  # pass-through when the model supports image content parts

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def _url(self, path: str) -> str:
        if not self.base_url:
            raise ProviderError("Base URL is not configured for this provider connection")
        return f"{self.base_url}{path}"

    async def chat(self, messages, model, *, temperature=None, max_tokens=None) -> ChatResult:
        import time

        start = time.perf_counter()
        payload: dict = {"model": model, "messages": messages}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.post(self._url("/chat/completions"), headers=self._headers(), json=payload)
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise _safe_error("Chat completion", exc) from None
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Chat completion returned an unexpected response shape")
        usage = data.get("usage") or None
        return ChatResult(text=text or "", model=model, token_usage=usage,
                          latency_ms=elapsed_ms(start), finish_reason=data.get("choices", [{}])[0].get("finish_reason"))

    async def embed(self, texts, model) -> EmbeddingResult:
        import time

        if not texts:
            return EmbeddingResult(vectors=[], model=model, dim=0)
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.post(self._url("/embeddings"), headers=self._headers(),
                                         json={"model": model, "input": texts})
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise _safe_error("Embedding request", exc) from None
        try:
            items = sorted(data["data"], key=lambda d: d.get("index", 0))
            vectors = [list(map(float, d["embedding"])) for d in items]
        except (KeyError, TypeError, ValueError):
            raise ProviderError("Embedding request returned an unexpected response shape")
        dim = len(vectors[0]) if vectors else 0
        return EmbeddingResult(vectors=vectors, model=model, dim=dim,
                               token_usage=data.get("usage") or None, latency_ms=elapsed_ms(start))

    async def list_models(self) -> list[DiscoveredModel]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.get(self._url("/models"), headers=self._headers())
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise _safe_error("Model discovery", exc) from None
        out = []
        for item in data.get("data", []) if isinstance(data, dict) else []:
            mid = item.get("id") if isinstance(item, dict) else None
            if mid:
                out.append(DiscoveredModel(model_id=mid, display_name=mid, capabilities=["chat"]))
        return out
