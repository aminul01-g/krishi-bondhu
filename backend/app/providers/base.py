"""Provider adapter protocol.

Every adapter implements chat/embed over HTTP (httpx) so no per-provider SDKs
are required. Adapters must:

* never log or echo API keys,
* raise :class:`ProviderError` with a safe, user-actionable message,
* return token usage only when the provider actually reported it (else None),
* declare capabilities honestly — e.g. Anthropic has no embeddings API.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


class ProviderError(Exception):
    """Safe provider failure (message contains no secrets)."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.message = message
        self.status = status


class AdapterCapabilityError(ProviderError):
    """The provider/model does not support the requested capability."""


@dataclass
class ChatResult:
    text: str
    model: str
    token_usage: dict | None = None  # {"prompt_tokens":..,"completion_tokens":..,"total_tokens":..} or None
    latency_ms: float | None = None
    finish_reason: str | None = None


@dataclass
class EmbeddingResult:
    vectors: list[list[float]]
    model: str
    dim: int
    token_usage: dict | None = None
    latency_ms: float | None = None


@dataclass
class DiscoveredModel:
    model_id: str
    display_name: str | None = None
    capabilities: list[str] = field(default_factory=list)


def elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)


class BaseProviderAdapter:
    provider_type: str = "base"
    supports_chat = True
    supports_embeddings = False
    supports_streaming = False
    supports_model_discovery = False
    supports_vision = False

    def __init__(self, *, api_key: str | None = None, base_url: str | None = None, timeout: float = 60.0):
        # Copy-pasted credentials/URLs commonly carry surrounding whitespace,
        # which would otherwise break scheme parsing (UnsupportedProtocol).
        self.api_key = api_key.strip() if isinstance(api_key, str) else api_key
        self.base_url = (base_url or "").strip().rstrip("/")
        self.timeout = timeout

    async def chat(self, messages: list[dict], model: str, *, temperature: float | None = None,
                   max_tokens: int | None = None) -> ChatResult:
        raise AdapterCapabilityError(f"{self.provider_type} adapter does not support chat")

    async def embed(self, texts: list[str], model: str) -> EmbeddingResult:
        raise AdapterCapabilityError(
            f"{self.provider_type} does not offer an embeddings API — configure a different embedding model"
        )

    async def rerank(self, query: str, texts: list[str], model: str) -> list[float]:
        """Return a relevance score per text, or raise AdapterCapabilityError."""
        raise AdapterCapabilityError(f"{self.provider_type} adapter does not support reranking")

    async def list_models(self) -> list[DiscoveredModel]:
        return []

    async def test_connection(self) -> dict:
        """Default probe: model discovery when supported, else a 1-token chat is NOT
        attempted implicitly; adapters override with a cheap discovery call."""
        models = await self.list_models()
        return {"ok": True, "detail": f"Connected; {len(models)} model(s) discovered", "model_count": len(models)}
