"""Google Gemini adapter over the native REST API (chat + embeddings)."""

from __future__ import annotations

import time

import httpx

from .base import BaseProviderAdapter, ChatResult, DiscoveredModel, EmbeddingResult, ProviderError, elapsed_ms


def _model_path(model: str) -> str:
    return model if model.startswith("models/") else f"models/{model}"


class GeminiAdapter(BaseProviderAdapter):
    provider_type = "gemini"
    supports_chat = True
    supports_embeddings = True
    supports_model_discovery = True
    supports_vision = True

    def __init__(self, *, api_key=None, base_url=None, timeout=60.0):
        super().__init__(api_key=api_key, base_url=base_url or "https://generativelanguage.googleapis.com/v1beta", timeout=timeout)

    def _key(self) -> str:
        if not self.api_key:
            raise ProviderError("Gemini API key is not configured for this connection")
        return self.api_key

    async def chat(self, messages, model, *, temperature=None, max_tokens=None) -> ChatResult:
        start = time.perf_counter()
        system_parts = [m["content"] for m in messages if m.get("role") == "system" and isinstance(m.get("content"), str)]
        contents = []
        for m in messages:
            if m.get("role") == "system":
                continue
            role = "model" if m.get("role") == "assistant" else "user"
            content = m.get("content")
            if isinstance(content, str):
                parts = [{"text": content}]
            else:  # multimodal parts passed through best-effort (text only extraction fallback)
                parts = [{"text": str(p.get("text", ""))} for p in content if isinstance(p, dict) and p.get("type") in ("text", None)]
                if not parts:
                    parts = [{"text": str(content)}]
            contents.append({"role": role, "parts": parts})
        payload: dict = {"contents": contents}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n".join(system_parts)}]}
        gen: dict = {}
        if temperature is not None:
            gen["temperature"] = temperature
        if max_tokens is not None:
            gen["maxOutputTokens"] = max_tokens
        if gen:
            payload["generationConfig"] = gen
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.post(f"{self.base_url}/{_model_path(model)}:generateContent",
                                         params={"key": self._key()}, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Gemini chat failed with HTTP {exc.response.status_code}: {exc.response.text[:300]}", status=exc.response.status_code) from None
        except httpx.HTTPError as exc:
            raise ProviderError(f"Gemini chat could not reach the provider endpoint ({exc.__class__.__name__})") from None
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Gemini chat returned an unexpected response shape")
        usage = data.get("usageMetadata") or None
        token_usage = None
        if usage:
            token_usage = {
                "prompt_tokens": usage.get("promptTokenCount"),
                "completion_tokens": usage.get("candidatesTokenCount"),
                "total_tokens": usage.get("totalTokenCount"),
            }
        return ChatResult(text=text, model=model, token_usage=token_usage, latency_ms=elapsed_ms(start))

    async def embed(self, texts, model) -> EmbeddingResult:
        if not texts:
            return EmbeddingResult(vectors=[], model=model, dim=0)
        start = time.perf_counter()
        requests = [{"model": _model_path(model), "content": {"parts": [{"text": t}]}} for t in texts]
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.post(f"{self.base_url}/{_model_path(model)}:batchEmbedContents",
                                         params={"key": self._key()}, json={"requests": requests})
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Gemini embedding failed with HTTP {exc.response.status_code}: {exc.response.text[:300]}", status=exc.response.status_code) from None
        except httpx.HTTPError as exc:
            raise ProviderError(f"Gemini embedding could not reach the provider endpoint ({exc.__class__.__name__})") from None
        try:
            vectors = [list(map(float, e["values"])) for e in data["embeddings"]]
        except (KeyError, TypeError, ValueError):
            raise ProviderError("Gemini embedding returned an unexpected response shape")
        dim = len(vectors[0]) if vectors else 0
        return EmbeddingResult(vectors=vectors, model=model, dim=dim, latency_ms=elapsed_ms(start))

    async def list_models(self) -> list[DiscoveredModel]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.get(f"{self.base_url}/models", params={"key": self._key()})
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Gemini model discovery failed with HTTP {exc.response.status_code}", status=exc.response.status_code) from None
        except httpx.HTTPError as exc:
            raise ProviderError(f"Gemini model discovery could not reach the provider endpoint ({exc.__class__.__name__})") from None
        out = []
        for m in data.get("models", []):
            name = (m.get("name") or "").replace("models/", "")
            if not name:
                continue
            caps = []
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" in methods:
                caps.append("chat")
            if "embedContent" in methods:
                caps.append("embedding")
            out.append(DiscoveredModel(model_id=name, display_name=m.get("displayName") or name, capabilities=caps))
        return out
