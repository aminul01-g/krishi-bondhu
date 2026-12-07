"""Provider presets + adapter factory.

Resolves a (possibly decrypted) credential + provider type to an adapter.
Resolution for a stored ModelConfiguration goes through its ProviderConnection;
model configurations without a connection (provider_type ``local``/``mock``)
resolve to the local/mock adapters.
"""

from __future__ import annotations

from .anthropic import AnthropicAdapter
from .base import BaseProviderAdapter, ProviderError
from .gemini import GeminiAdapter
from .huggingface import HuggingFaceAdapter
from .mock import LocalEmbeddingAdapter, MockProviderAdapter
from .openai_compatible import OpenAICompatibleAdapter

# provider_type -> defaults. ``requires_base_url`` presets must supply one in the UI.
PROVIDER_PRESETS: dict[str, dict] = {
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "adapter": "openai_compatible", "requires_key": True},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "adapter": "openai_compatible", "requires_key": True},
    "groq": {"label": "Groq", "base_url": "https://api.groq.com/openai/v1", "adapter": "openai_compatible", "requires_key": True},
    "ollama": {"label": "Ollama (local)", "base_url": "http://localhost:11434/v1", "adapter": "openai_compatible", "requires_key": False},
    "vllm": {"label": "vLLM-compatible", "base_url": "http://localhost:8000/v1", "adapter": "openai_compatible", "requires_key": False},
    "custom": {"label": "Custom OpenAI-compatible endpoint", "base_url": "", "adapter": "openai_compatible", "requires_key": False, "requires_base_url": True},
    "openai_compatible": {"label": "OpenAI-compatible", "base_url": "", "adapter": "openai_compatible", "requires_key": False, "requires_base_url": True},
    "gemini": {"label": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta", "adapter": "gemini", "requires_key": True},
    "anthropic": {"label": "Anthropic", "base_url": "https://api.anthropic.com/v1", "adapter": "anthropic", "requires_key": True},
    "huggingface": {"label": "Hugging Face", "base_url": "https://router.huggingface.co/v1", "adapter": "huggingface", "requires_key": True},
    "mock": {"label": "Mock (deterministic — tests/demo only)", "base_url": "", "adapter": "mock", "requires_key": False},
    "local": {"label": "Local model (sentence-transformers)", "base_url": "", "adapter": "local", "requires_key": False},
}

_ADAPTER_CLASSES = {
    "openai_compatible": OpenAICompatibleAdapter,
    "gemini": GeminiAdapter,
    "anthropic": AnthropicAdapter,
    "huggingface": HuggingFaceAdapter,
    "mock": MockProviderAdapter,
    "local": LocalEmbeddingAdapter,
}


def get_adapter(provider_type: str, *, api_key: str | None = None, base_url: str | None = None) -> BaseProviderAdapter:
    preset = PROVIDER_PRESETS.get((provider_type or "").lower())
    if preset is None:
        raise ProviderError(f"Unknown provider type '{provider_type}'. Supported: {', '.join(sorted(PROVIDER_PRESETS))}")
    adapter_kind = preset["adapter"]
    cls = _ADAPTER_CLASSES[adapter_kind]
    effective_base = base_url or preset.get("base_url") or None
    if preset.get("requires_base_url") and not effective_base:
        raise ProviderError(f"A base URL is required for provider type '{provider_type}'")
    if adapter_kind == "local":
        return cls()
    if adapter_kind == "mock":
        return cls()
    if adapter_kind == "huggingface":
        return cls(api_key=api_key, base_url=effective_base)
    return cls(api_key=api_key, base_url=effective_base)


def list_presets() -> list[dict]:
    return [
        {
            "provider_type": key,
            "label": v["label"],
            "default_base_url": v.get("base_url") or None,
            "requires_key": bool(v.get("requires_key")),
            "requires_base_url": bool(v.get("requires_base_url")),
            "adapter": v["adapter"],
        }
        for key, v in sorted(PROVIDER_PRESETS.items())
    ]
