"""Multi-provider adapter layer (chat / embedding / discovery)."""

from .base import (
    AdapterCapabilityError,
    BaseProviderAdapter,
    ChatResult,
    DiscoveredModel,
    EmbeddingResult,
    ProviderError,
)
from .factory import PROVIDER_PRESETS, get_adapter, list_presets

__all__ = [
    "AdapterCapabilityError",
    "BaseProviderAdapter",
    "ChatResult",
    "DiscoveredModel",
    "EmbeddingResult",
    "PROVIDER_PRESETS",
    "ProviderError",
    "get_adapter",
    "list_presets",
]
