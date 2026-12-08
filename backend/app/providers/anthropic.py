"""Anthropic adapter (Messages API). Anthropic offers no embeddings API, so
embedding requests fail with a clear capability error by design."""

from __future__ import annotations

import time

import httpx

from .base import BaseProviderAdapter, ChatResult, DiscoveredModel, ProviderError, elapsed_ms


class AnthropicAdapter(BaseProviderAdapter):
    provider_type = "anthropic"
    supports_chat = True
    supports_embeddings = False
    supports_model_discovery = True

    def __init__(self, *, api_key=None, base_url=None, timeout=60.0):
        super().__init__(api_key=api_key, base_url=base_url or "https://api.anthropic.com/v1", timeout=timeout)

    def _headers(self) -> dict:
        if not self.api_key:
            raise ProviderError("Anthropic API key is not configured for this connection")
        return {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}

    async def chat(self, messages, model, *, temperature=None, max_tokens=None) -> ChatResult:
        start = time.perf_counter()
        system = "\n".join(m["content"] for m in messages if m.get("role") == "system" and isinstance(m.get("content"), str)) or None
        payload: dict = {
            "model": model,
            "max_tokens": max_tokens or 1024,
            "messages": [
                {"role": "assistant" if m.get("role") == "assistant" else "user",
                 "content": m.get("content") if isinstance(m.get("content"), str) else str(m.get("content"))}
                for m in messages if m.get("role") != "system"
            ],
        }
        if system:
            payload["system"] = system
        if temperature is not None:
            payload["temperature"] = temperature
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.post(f"{self.base_url}/messages", headers=self._headers(), json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Anthropic chat failed with HTTP {exc.response.status_code}: {exc.response.text[:300]}", status=exc.response.status_code) from None
        except httpx.HTTPError as exc:
            raise ProviderError(f"Anthropic chat could not reach the provider endpoint ({exc.__class__.__name__})") from None
        try:
            text = "".join(b.get("text", "") for b in data["content"] if isinstance(b, dict) and b.get("type") == "text")
        except (KeyError, TypeError):
            raise ProviderError("Anthropic chat returned an unexpected response shape")
        usage = data.get("usage") or None
        token_usage = None
        if usage:
            token_usage = {"prompt_tokens": usage.get("input_tokens"), "completion_tokens": usage.get("output_tokens"),
                           "total_tokens": (usage.get("input_tokens") or 0) + (usage.get("output_tokens") or 0)}
        return ChatResult(text=text, model=model, token_usage=token_usage, latency_ms=elapsed_ms(start))

    async def list_models(self) -> list[DiscoveredModel]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
                resp = await client.get(f"{self.base_url}/models", headers=self._headers())
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Anthropic model discovery failed with HTTP {exc.response.status_code}", status=exc.response.status_code) from None
        except httpx.HTTPError as exc:
            raise ProviderError(f"Anthropic model discovery could not reach the provider endpoint ({exc.__class__.__name__})") from None
        out = []
        for m in data.get("data", []):
            mid = m.get("id") if isinstance(m, dict) else None
            if mid:
                out.append(DiscoveredModel(model_id=mid, display_name=m.get("display_name") or mid, capabilities=["chat"]))
        return out
