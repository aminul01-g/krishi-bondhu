"""Platform studio tests: workspaces, providers/models, KB ingestion, RAG
playground, traces, evaluation, agents, workflows, isolation.

Uses the deterministic Mock provider adapter (hashing embeddings + canned
grounded chat) so the journey runs without any real API credentials. Live
provider HTTP paths are covered separately in test_provider_adapters.py
with httpx MockTransport.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.dependencies import get_current_user
from app.core.crypto import decrypt_secret, encrypt_secret
from app.main import app
from app.models.db_models import User
from app.models.platform_models import IngestionJob


@pytest.fixture()
def studio(test_client, db_session):
    # Session-scoped engine + committed rows persist across tests, so use
    # unique ids/usernames per test to avoid PK collisions.
    import uuid

    base = 1000 + (uuid.uuid4().int % 900000)
    u1 = User(id=base, username=f"studio_owner_{base}", hashed_password="x", external_id=f"ext-{base}")
    u2 = User(id=base + 1, username=f"studio_other_{base}", hashed_password="x", external_id=f"ext-{base + 1}")
    db_session.add_all([u1, u2])
    # No commit here: this sync fixture cannot await the async session commit;
    # the first API call's commit flushes these rows (expire_on_commit=False).
    # The auth override builds a fresh transient User per request (like real
    # per-request loading) so session rollbacks in job processing cannot
    # expire a shared object held across TestClient threads.
    holder = {"user_id": u1.id, "other_id": u2.id}

    def _current_user():
        uid = holder["user_id"]
        return User(id=uid, username=f"studio_user_{uid}", hashed_password="x", external_id=f"ext-{uid}")

    app.dependency_overrides[get_current_user] = _current_user
    yield test_client, holder, u1, u2


async def _process_job(db_session, job_id):
    from app.jobs.worker import process_job

    job = (await db_session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().one()
    return await process_job(db_session, job)


def _make_workspace(client) -> str:
    resp = client.get("/api/workspaces")
    assert resp.status_code == 200
    ws = resp.json()["workspaces"][0]
    return ws["id"]


def _make_mock_stack(client, ws_id):
    """Provider + chat + embedding models. Returns (provider_id, chat_id, embed_id)."""
    headers = {"X-Workspace-Id": ws_id}
    r = client.post("/api/providers", json={"name": "Mock", "provider_type": "mock", "is_default": True}, headers=headers)
    assert r.status_code == 201, r.text
    provider_id = r.json()["id"]
    r = client.post(f"/api/providers/{provider_id}/test-connection", headers=headers)
    assert r.json()["ok"] is True
    r = client.post("/api/models", json={
        "provider_connection_id": provider_id, "model_id": "mock-chat", "display_name": "Mock Chat",
        "role": "chat", "is_default": True,
    }, headers=headers)
    assert r.status_code == 201, r.text
    chat_id = r.json()["id"]
    r = client.post("/api/models", json={
        "provider_connection_id": provider_id, "model_id": "mock-embed", "display_name": "Mock Embed",
        "role": "embedding", "embedding_dim": 64, "is_default": True,
    }, headers=headers)
    assert r.status_code == 201, r.text
    embed_id = r.json()["id"]
    return provider_id, chat_id, embed_id


@pytest.mark.asyncio
async def test_definition_of_done_journey(studio, db_session):
    client, holder, u1, u2 = studio
    ws_id = _make_workspace(client)
    headers = {"X-Workspace-Id": ws_id}
    provider_id, chat_id, embed_id = _make_mock_stack(client, ws_id)

    # Knowledge base + document upload -> async ingestion (driven directly)
    r = client.post("/api/knowledge-bases", json={
        "name": "Rice Advisory", "embedding_model_config_id": embed_id,
        "chunking_config": {"strategy": "recursive", "chunk_size": 400, "overlap": 50},
    }, headers=headers)
    assert r.status_code == 201, r.text
    kb_id = r.json()["id"]

    text = (
        "Rice stem borer management. Stem borer causes dead hearts in the vegetative stage. "
        "Use pheromone traps, conserve egg parasitoids, and apply need-based insecticide only "
        "when dead-heart incidence exceeds five percent.\n\n"
        "Balanced fertilizer for rice: apply urea in three splits, basal at transplanting, "
        "then at tillering and panicle initiation based on a soil test."
    )
    r = client.post(
        f"/api/knowledge-bases/{kb_id}/documents/upload",
        files={"file": ("rice.txt", text.encode(), "text/plain")},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    doc = r.json()["document"]
    job_id = r.json()["job"]["id"]
    assert await _process_job(db_session, job_id) is True

    r = client.get(f"/api/documents/{doc['id']}", headers=headers)
    assert r.json()["status"] == "ready"
    assert r.json()["chunk_count"] >= 1

    # RAG configuration + retrieval inspection (real measured scores)
    r = client.post("/api/rag-configurations", json={
        "name": "Default RAG", "knowledge_base_ids": [kb_id], "chat_model_config_id": chat_id,
        "embedding_model_config_id": embed_id, "retrieval_method": "hybrid", "top_k": 3,
    }, headers=headers)
    assert r.status_code == 201, r.text
    rag_id = r.json()["id"]

    r = client.post("/api/rag/retrieve", json={"query": "stem borer dead heart", "rag_config_id": rag_id}, headers=headers)
    assert r.status_code == 200, r.text
    results = r.json()["results"]
    assert results, "expected at least one retrieved chunk"
    assert all(isinstance(x["score"], (int, float)) for x in results)
    assert any("stem borer" in x["text"].lower() for x in results)

    # Playground conversation persists, cites, and traces
    r = client.post("/api/playground/conversations", json={"rag_config_id": rag_id}, headers=headers)
    assert r.status_code == 201, r.text
    conv_id = r.json()["id"]
    r = client.post(f"/api/playground/conversations/{conv_id}/chat",
                    json={"message": "How do I manage stem borer in rice?"}, headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["citations"], "chat answer must carry citations from retrieval"
    assert body["citations"][0]["document_id"] == doc["id"]
    assert body["trace_id"]

    r = client.get(f"/api/playground/conversations/{conv_id}", headers=headers)
    assert len(r.json()["messages"]) == 2

    r = client.get("/api/traces", headers=headers)
    assert r.status_code == 200
    traces = r.json()["traces"]
    assert any(t["id"] == body["trace_id"] and t["status"] == "ok" for t in traces)

    # Model comparison: second mock chat model
    r = client.post("/api/models", json={
        "provider_connection_id": provider_id, "model_id": "mock-chat", "display_name": "Mock Chat 2", "role": "chat",
    }, headers=headers)
    chat2_id = r.json()["id"]
    r = client.post("/api/playground/compare", json={
        "message": "When should urea be applied?", "model_config_ids": [chat_id, chat2_id], "rag_config_id": rag_id,
    }, headers=headers)
    assert r.status_code == 200, r.text
    compare_results = r.json()["results"]
    assert len(compare_results) == 2 and all(x["ok"] for x in compare_results)
    assert all(x["latency_ms"] is not None for x in compare_results)

    # Evaluation: deterministic retrieval metrics on the ingested document
    r = client.post("/api/evaluation-datasets", json={"name": "Rice QA"}, headers=headers)
    dataset_id = r.json()["id"]
    r = client.post(f"/api/evaluation-datasets/{dataset_id}/items", json={
        "question": "How to control stem borer?",
        "reference_answer": "Use pheromone traps and need-based insecticide above threshold.",
        "expected_document_ids": [doc["id"]],
    }, headers=headers)
    assert r.status_code == 201, r.text
    r = client.post(f"/api/evaluation-datasets/{dataset_id}/runs", json={"rag_config_id": rag_id}, headers=headers)
    assert r.status_code == 201, r.text
    run_id = r.json()["run"]["id"]
    run_job_id = r.json()["job_id"]
    assert await _process_job(db_session, run_job_id) is True
    r = client.get(f"/api/evaluation-runs/{run_id}", headers=headers)
    run = r.json()
    assert run["status"] == "completed", run
    assert run["metrics"]["retrieval_hit_rate"] == 1.0
    assert run["config_snapshot"]["knowledge_base_ids"] == [kb_id]

    # Agent chat through the same grounded path
    r = client.post("/api/agents", json={
        "name": "Rice Advisory Agent", "knowledge_base_ids": [kb_id],
        "tool_names": ["kb_search"], "model_config_id": chat_id, "language": "en",
        "system_prompt": "Answer from sources and cite them.",
    }, headers=headers)
    assert r.status_code == 201, r.text
    agent_id = r.json()["id"]
    r = client.post("/api/playground/conversations", json={"agent_id": agent_id}, headers=headers)
    agent_conv = r.json()["id"]
    r = client.post(f"/api/playground/conversations/{agent_conv}/chat",
                    json={"message": "Fertilizer splits for rice?"}, headers=headers)
    assert r.status_code == 200 and r.json()["citations"], r.text

    # Workflow: ingest text -> retrieve -> generate -> output (real executor)
    r = client.post("/api/workflows", json={
        "name": "Ingest and answer",
        "graph": {
            "nodes": [
                {"id": "ingest", "type": "ingest_from_text", "config": {"knowledge_base_id": kb_id, "title": "Workflow note"}},
                {"id": "retrieve", "type": "kb_retrieve", "config": {"knowledge_base_ids": [kb_id], "top_k": 3}},
                {"id": "answer", "type": "llm_generate", "config": {"model_config_id": chat_id}},
                {"id": "out", "type": "output", "config": {}},
            ],
            "edges": [
                {"source": "ingest", "target": "retrieve"},
                {"source": "retrieve", "target": "answer"},
                {"source": "answer", "target": "out"},
            ],
        },
    }, headers=headers)
    assert r.status_code == 201, r.text
    workflow_id = r.json()["id"]
    r = client.post(f"/api/workflows/{workflow_id}/execute",
                    json={"inputs": {"text": "Aman rice is transplanted from mid June to early August in Bangladesh.", "query": "When is Aman rice transplanted?"}},
                    headers=headers)
    assert r.status_code == 201, r.text
    execution_id = r.json()["execution"]["id"]
    flow_job_id = r.json()["job_id"]
    assert await _process_job(db_session, flow_job_id) is True
    r = client.get(f"/api/workflows/executions/{execution_id}", headers=headers)
    execution = r.json()
    assert execution["status"] == "completed", execution
    assert "retrieve" in (execution.get("node_results") or {}), execution
    assert execution["node_results"]["retrieve"]["output"]["sources"]
    assert execution["node_results"]["answer"]["output"]["text"]

    # --- Workspace isolation: second user sees none of this -------------------
    holder["user_id"] = holder["other_id"]
    other_headers = {"X-Workspace-Id": ws_id}
    r = client.get(f"/api/knowledge-bases/{kb_id}", headers=other_headers)
    assert r.status_code == 404
    r = client.get("/api/traces", headers={"X-Workspace-Id": ws_id})
    # user2 has no membership in ws_id -> workspace resolution falls back only
    # when header absent; with a foreign header it must 404.
    assert r.status_code == 404


def test_credential_encryption_and_rotation(studio, db_session):
    client, holder, u1, u2 = studio
    ws_id = _make_workspace(client)
    headers = {"X-Workspace-Id": ws_id}
    secret = "sk-test-secret-value-1234"
    r = client.post("/api/providers", json={
        "name": "Custom", "provider_type": "custom", "base_url": "https://example.invalid/v1", "api_key": secret,
    }, headers=headers)
    assert r.status_code == 201, r.text
    body = r.json()
    assert "api_key" not in body and "encrypted_api_key" not in body
    assert secret not in r.text
    assert body["has_api_key"] is True
    # DB-level ciphertext check lives in test_credential_stored_encrypted_in_db.


def test_crypto_roundtrip():
    cipher = encrypt_secret("sk-live-1234567890")
    assert cipher and "sk-live-1234567890" not in cipher
    assert decrypt_secret(cipher) == "sk-live-1234567890"
    assert decrypt_secret(None) is None
    assert encrypt_secret(None) is None


@pytest.mark.asyncio
async def test_credential_stored_encrypted_in_db(studio, db_session):
    client, holder, u1, u2 = studio
    ws_id = _make_workspace(client)
    headers = {"X-Workspace-Id": ws_id}
    secret = "sk-db-check-secret-9999"
    r = client.post("/api/providers", json={
        "name": "Custom2", "provider_type": "custom", "base_url": "https://example.invalid/v1", "api_key": secret,
    }, headers=headers)
    provider_id = r.json()["id"]
    from app.models.platform_models import ProviderConnection

    row = (await db_session.execute(select(ProviderConnection).where(ProviderConnection.id == provider_id))).scalars().one()
    assert row.encrypted_api_key != secret
    assert decrypt_secret(row.encrypted_api_key) == secret

    # Rotation replaces ciphertext and resets test status.
    r = client.patch(f"/api/providers/{provider_id}", json={"api_key": "sk-rotated-secret-0000"}, headers=headers)
    assert r.status_code == 200
    row2 = (await db_session.execute(select(ProviderConnection).where(ProviderConnection.id == provider_id))).scalars().one()
    assert decrypt_secret(row2.encrypted_api_key) == "sk-rotated-secret-0000"
    assert row2.last_test_status == "untested"
    assert "sk-rotated" not in r.text


def test_capability_guards(studio):
    client, holder, u1, u2 = studio
    ws_id = _make_workspace(client)
    headers = {"X-Workspace-Id": ws_id}
    r = client.post("/api/providers", json={"name": "Anthropic", "provider_type": "anthropic"}, headers=headers)
    assert r.status_code == 201
    anthropic_id = r.json()["id"]
    # Anthropic embedding model must be rejected with a clear message.
    r = client.post("/api/models", json={
        "provider_connection_id": anthropic_id, "model_id": "claude-3-sonnet-20240229", "role": "embedding",
    }, headers=headers)
    assert r.status_code == 400 and "embeddings" in r.json()["detail"].lower()

    # Unknown agent tool rejected.
    r = client.post("/api/agents", json={"name": "Bad Agent", "tool_names": ["nonexistent_tool"]}, headers=headers)
    assert r.status_code == 400

    # Invalid workflow node type rejected at save time.
    r = client.post("/api/workflows", json={
        "name": "Bad", "graph": {"nodes": [{"id": "x", "type": "teleport", "config": {}}], "edges": []},
    }, headers=headers)
    assert r.status_code == 400


def test_upload_validation_and_duplicates(studio, db_session):
    client, holder, u1, u2 = studio
    ws_id = _make_workspace(client)
    headers = {"X-Workspace-Id": ws_id}
    _, _, embed_id = _make_mock_stack(client, ws_id)
    r = client.post("/api/knowledge-bases", json={"name": "Docs", "embedding_model_config_id": embed_id}, headers=headers)
    kb_id = r.json()["id"]

    r = client.post(f"/api/knowledge-bases/{kb_id}/documents/upload",
                    files={"file": ("evil.exe", b"MZ\x90\x00", "application/octet-stream")}, headers=headers)
    assert r.status_code == 400

    r = client.post(f"/api/knowledge-bases/{kb_id}/documents/upload",
                    files={"file": ("a.txt", b"hello rice", "text/plain")}, headers=headers)
    assert r.status_code == 201
    r = client.post(f"/api/knowledge-bases/{kb_id}/documents/upload",
                    files={"file": ("a-copy.txt", b"hello rice", "text/plain")}, headers=headers)
    assert r.status_code == 409 and "already exists" in r.json()["detail"]


@pytest.mark.asyncio
async def test_failed_ingestion_is_inspectable_and_retryable(studio, db_session):
    client, holder, u1, u2 = studio
    ws_id = _make_workspace(client)
    headers = {"X-Workspace-Id": ws_id}
    _, _, embed_id = _make_mock_stack(client, ws_id)
    r = client.post("/api/knowledge-bases", json={"name": "Retry KB", "embedding_model_config_id": embed_id}, headers=headers)
    kb_id = r.json()["id"]
    r = client.post(f"/api/knowledge-bases/{kb_id}/documents/text",
                    json={"title": "Note", "text": "Rice fertilizer urea splits and soil test guidance."}, headers=headers)
    assert r.status_code == 201, r.text
    job_id = r.json()["job"]["id"]

    # Break embedding: point the KB at an Anthropic chat model (no embeddings API),
    # so embedding fails with a capability error on every attempt.
    r = client.post("/api/providers", json={"name": "Anthropic", "provider_type": "anthropic"}, headers=headers)
    anthropic_id = r.json()["id"]
    r = client.post("/api/models", json={
        "provider_connection_id": anthropic_id, "model_id": "claude-test", "role": "chat",
    }, headers=headers)
    bad_embed_model_id = r.json()["id"]
    from app.models.platform_models import KnowledgeBase

    kb = (await db_session.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id))).scalars().one()
    kb.embedding_model_config_id = bad_embed_model_id
    await db_session.commit()

    from app.jobs.worker import process_job

    for _ in range(3):
        job = (await db_session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().one()
        await process_job(db_session, job)
    job = (await db_session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().one()
    assert job.status == "failed" and job.error
    assert job.attempts == 3

    # Repair config and retry via API.
    kb = (await db_session.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id))).scalars().one()
    kb.embedding_model_config_id = embed_id
    await db_session.commit()
    r = client.post(f"/api/ingestion-jobs/{job_id}/retry", headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "pending"
    job = (await db_session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().one()
    assert await process_job(db_session, job) is True


def test_unit_chunking_bm25_and_metrics():
    from app.rag.chunking import chunk_text
    from app.rag.metrics import retrieval_metrics_for_item
    from app.rag.retrieval import bm25_scores, tokenize

    text = "\n\n".join([f"Paragraph {i} about rice fertilizer urea split application." for i in range(10)])
    chunks = chunk_text(text, strategy="paragraph", chunk_size=200, overlap=20)
    assert len(chunks) > 1 and all(len(c) <= 260 for c in chunks)
    assert chunk_text("", strategy="fixed") == []
    with pytest.raises(ValueError):
        chunk_text("x", strategy="bogus")

    docs = [tokenize("rice stem borer pheromone traps"), tokenize("weather forecast today"), tokenize("urea fertilizer splits")]
    scores = bm25_scores(tokenize("stem borer"), docs)
    assert scores[0] > scores[1] and scores[0] > scores[2]

    m = retrieval_metrics_for_item(["a", "b"], ["d1", "d2"], ["b"], ["d1"])
    assert m["hit"] == 1.0 and m["reciprocal_rank"] == 1.0  # doc d1 matches expected docs at rank 1
    m2 = retrieval_metrics_for_item(["a", "b"], ["x", "y"], ["b"], [])
    assert m2["hit"] == 1.0 and m2["reciprocal_rank"] == 0.5


@pytest.mark.asyncio
async def test_register_intent_stored_in_db(studio, db_session):
    client, holder, u1, u2 = studio
    import uuid as _uuid

    username = f"intent_db_{_uuid.uuid4().hex[:8]}"
    r = client.post("/api/auth/register", json={"username": username, "password": "password-123", "intent": "farmer"})
    assert r.status_code == 201, r.text
    row = (await db_session.execute(select(User).where(User.username == username))).scalars().one()
    assert row.intent == "farmer"

    r = client.post("/api/auth/register", json={"username": username + "x", "password": "password-123", "intent": "wizard"})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_patch_me_intent(studio, db_session):
    client, holder, u1, u2 = studio
    r = client.patch("/api/auth/me/intent", json={"intent": "builder"})
    assert r.status_code == 200 and r.json()["intent"] == "builder", r.text
    r = client.patch("/api/auth/me/intent", json={"intent": "nope"})
    assert r.status_code == 400
    # /me reflects the stored intent (override returns transient user; DB row is authoritative)
    row = (await db_session.execute(select(User).where(User.id == holder["user_id"]))).scalars().one()
    # NOTE: the PATCH endpoint selects by current_user.id; the studio override
    # builds a transient User with that id, so the DB row must have been updated.
    assert row.intent == "builder"


@pytest.mark.asyncio
async def test_url_fetch_ssrf_guards():
    from app.rag.url_fetch import UrlFetchError, fetch_url

    with pytest.raises(UrlFetchError):
        await fetch_url("http://127.0.0.1/admin")
    with pytest.raises(UrlFetchError):
        await fetch_url("file:///etc/passwd")
    with pytest.raises(UrlFetchError):
        await fetch_url("http://169.254.169.254/latest/meta-data/")
