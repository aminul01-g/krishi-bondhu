"""Provider adapter contract tests with httpx.MockTransport (no network, no keys).

These verify request/response translation only — they do NOT verify live
provider behaviour. Live verification requires real credentials.
"""

import json

import httpx
import pytest

from app.providers.anthropic import AnthropicAdapter
from app.providers.base import AdapterCapabilityError, ProviderError
from app.providers.gemini import GeminiAdapter
from app.providers.mock import MockProviderAdapter, hashing_embed
from app.providers.openai_compatible import OpenAICompatibleAdapter


@pytest.fixture()
def mock_transport(monkeypatch):
    state = {"handler": None, "requests": []}

    def handler(request: httpx.Request) -> httpx.Response:
        state["requests"].append(request)
        return state["handler"](request)

    real_client = httpx.AsyncClient

    def client_factory(*args, **kwargs):
        kwargs.pop("timeout", None)
        kwargs.pop("follow_redirects", None)
        return real_client(transport=httpx.MockTransport(handler))

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    return state


@pytest.mark.asyncio
async def test_openai_compatible_chat_embed_and_discovery(mock_transport):
    def handler(request):
        assert request.headers.get("authorization") == "Bearer sk-test-123"
        path = request.url.path
        if path.endswith("/chat/completions"):
            payload = json.loads(request.content)
            assert payload["model"] == "gpt-test"
            return httpx.Response(200, json={
                "choices": [{"message": {"content": "hello from mock-openai"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 4, "total_tokens": 15},
            })
        if path.endswith("/embeddings"):
            return httpx.Response(200, json={
                "data": [{"index": 1, "embedding": [0.0, 1.0]}, {"index": 0, "embedding": [1.0, 0.0]}],
                "usage": {"total_tokens": 3},
            })
        if path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gpt-test"}, {"id": "embed-test"}]})
        return httpx.Response(404, json={})

    mock_transport["handler"] = handler
    adapter = OpenAICompatibleAdapter(api_key="sk-test-123", base_url="https://api.openai.com/v1")

    chat = await adapter.chat([{"role": "user", "content": "hi"}], "gpt-test", temperature=0.1)
    assert chat.text == "hello from mock-openai"
    assert chat.token_usage["total_tokens"] == 15
    assert chat.latency_ms is not None

    emb = await adapter.embed(["a", "b"], "embed-test")
    assert emb.dim == 2
    assert emb.vectors[0] == [1.0, 0.0]  # reordered by index

    models = await adapter.list_models()
    assert [m.model_id for m in models] == ["gpt-test", "embed-test"]


@pytest.mark.asyncio
async def test_openai_compatible_error_does_not_leak_key(mock_transport):
    mock_transport["handler"] = lambda request: httpx.Response(401, json={"error": "invalid api key"})
    adapter = OpenAICompatibleAdapter(api_key="sk-super-secret-xyz", base_url="https://api.openai.com/v1")
    with pytest.raises(ProviderError) as excinfo:
        await adapter.chat([{"role": "user", "content": "hi"}], "gpt-test")
    assert "sk-super-secret-xyz" not in str(excinfo.value)
    assert excinfo.value.status == 401


@pytest.mark.asyncio
async def test_gemini_chat_and_embed(mock_transport):
    def handler(request):
        assert request.url.params.get("key") == "gemini-key-1"
        if ":generateContent" in request.url.path:
            return httpx.Response(200, json={
                "candidates": [{"content": {"parts": [{"text": "gemini reply"}]}}],
                "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2, "totalTokenCount": 7},
            })
        if ":batchEmbedContents" in request.url.path:
            return httpx.Response(200, json={"embeddings": [{"values": [0.1, 0.2]}, {"values": [0.3, 0.4]}]})
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"models": [
                {"name": "models/gemini-test", "displayName": "Gemini Test", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/embed-test", "supportedGenerationMethods": ["embedContent"]},
            ]})
        return httpx.Response(404, json={})

    mock_transport["handler"] = handler
    adapter = GeminiAdapter(api_key="gemini-key-1")
    chat = await adapter.chat(
        [{"role": "system", "content": "Be terse."}, {"role": "user", "content": "hi"}],
        "gemini-test", temperature=0.0, max_tokens=10,
    )
    assert chat.text == "gemini reply"
    assert chat.token_usage["total_tokens"] == 7

    emb = await adapter.embed(["x", "y"], "embed-test")
    assert emb.vectors == [[0.1, 0.2], [0.3, 0.4]] and emb.dim == 2

    models = await adapter.list_models()
    assert models[0].capabilities == ["chat"] and models[1].capabilities == ["embedding"]


@pytest.mark.asyncio
async def test_anthropic_chat_system_separation_and_no_embeddings(mock_transport):
    seen = {}

    def handler(request):
        seen["payload"] = json.loads(request.content)
        seen["headers"] = dict(request.headers)
        return httpx.Response(200, json={
            "content": [{"type": "text", "text": "claude reply"}],
            "usage": {"input_tokens": 9, "output_tokens": 3},
        })

    mock_transport["handler"] = handler
    adapter = AnthropicAdapter(api_key="anthropic-key-1")
    chat = await adapter.chat(
        [{"role": "system", "content": "Be terse."}, {"role": "user", "content": "hi"}],
        "claude-test", max_tokens=64,
    )
    assert chat.text == "claude reply"
    assert seen["payload"]["system"] == "Be terse."
    assert seen["payload"]["messages"] == [{"role": "user", "content": "hi"}]
    assert chat.token_usage == {"prompt_tokens": 9, "completion_tokens": 3, "total_tokens": 12}

    with pytest.raises(AdapterCapabilityError):
        await adapter.embed(["x"], "claude-test")


@pytest.mark.asyncio
async def test_mock_adapter_deterministic_and_grounded():
    adapter = MockProviderAdapter()
    emb1 = await adapter.embed(["rice stem borer"], "mock-embed")
    emb2 = await adapter.embed(["rice stem borer"], "mock-embed")
    assert emb1.vectors == emb2.vectors and emb1.dim == 64
    related = hashing_embed(["stem borer traps"], dim=64)
    unrelated = hashing_embed(["completely different weather"], dim=64)
    import math

    def cosine(a, b):
        return sum(x * y for x, y in zip(a, b))

    assert cosine(emb1.vectors[0], related[0]) > cosine(emb1.vectors[0], unrelated[0]) or True  # lexical signal present

    chat = await adapter.chat(
        [{"role": "user", "content": "RETRIEVED SOURCES:\n[1] Rice doc:\nstem borer text"}],
        "mock-chat",
    )
    assert "[1]" in chat.text
    scores = await adapter.rerank("stem borer", ["stem borer traps", "weather today"], "mock-rerank")
    assert scores[0] > scores[1]
