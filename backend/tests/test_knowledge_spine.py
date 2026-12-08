"""Knowledge-spine tests: KB provenance metadata, document review workflow,
farmer feedback loop, and retrieval exclusion of rejected documents.

All tests run against in-memory SQLite through the shared fixtures; nothing
here depends on a live provider or Postgres.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.dependencies import get_current_user
from app.main import app
from app.models.db_models import User
from app.models.platform_models import Document, DocumentChunk, FarmerFeedback, IngestionJob, KnowledgeBase
from app.rag.retrieval import retrieve_chunks


@pytest.fixture()
def spine(test_client, db_session):
    """Authenticated studio client with a fresh workspace and unique user ids."""
    base = 2000 + (uuid.uuid4().int % 900000)
    user = User(id=base, username=f"spine_{base}", hashed_password="x", external_id=f"ext-{base}")
    db_session.add(user)
    holder = {"user_id": user.id}

    def _current_user():
        uid = holder["user_id"]
        return User(id=uid, username=f"spine_user_{uid}", hashed_password="x", external_id=f"ext-{uid}")

    app.dependency_overrides[get_current_user] = _current_user
    yield test_client, holder
    app.dependency_overrides.pop(get_current_user, None)


def _workspace_id(client) -> str:
    resp = client.get("/api/workspaces")
    assert resp.status_code == 200
    return resp.json()["workspaces"][0]["id"]


def _create_kb(client, ws_id, **overrides):
    payload = {
        "name": "Rice advisories",
        "crop_tags": ["rice", "ধান"],
        "region": "Rangpur",
        "season": "Aman",
        "source_authority": "DAE",
        "trust_level": "expert",
        **overrides,
    }
    return client.post("/api/knowledge-bases", json=payload, headers={"X-Workspace-Id": ws_id})


def test_kb_provenance_metadata_roundtrip(spine):
    client, _ = spine
    ws_id = _workspace_id(client)
    resp = _create_kb(client, ws_id)
    assert resp.status_code == 201, resp.text
    kb = resp.json()
    assert kb["crop_tags"] == ["rice", "ধান"]
    assert kb["region"] == "Rangpur"
    assert kb["season"] == "Aman"
    assert kb["source_authority"] == "DAE"
    assert kb["trust_level"] == "expert"

    # Metadata is editable, and the update is persisted.
    resp = client.patch(
        f"/api/knowledge-bases/{kb['id']}",
        json={"trust_level": "verified", "region": "Rajshahi"},
        headers={"X-Workspace-Id": ws_id},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["trust_level"] == "verified"
    assert resp.json()["region"] == "Rajshahi"


def test_kb_rejects_unknown_trust_level(spine):
    client, _ = spine
    ws_id = _workspace_id(client)
    resp = _create_kb(client, ws_id, trust_level="official-ish")
    assert resp.status_code == 400
    kb = _create_kb(client, ws_id, name="Valid KB").json()
    resp = client.patch(
        f"/api/knowledge-bases/{kb['id']}",
        json={"trust_level": "nope"},
        headers={"X-Workspace-Id": ws_id},
    )
    assert resp.status_code == 400


def test_document_review_workflow(spine, db_session):
    client, _ = spine
    ws_id = _workspace_id(client)
    kb = _create_kb(client, ws_id).json()
    resp = client.post(
        f"/api/knowledge-bases/{kb['id']}/documents/text",
        json={"title": "Aman rice guide", "text": "Transplant Aman rice in July. Monitor stem borer."},
        headers={"X-Workspace-Id": ws_id},
    )
    assert resp.status_code == 201, resp.text
    doc_id = resp.json()["document"]["id"]
    assert resp.json()["document"]["review_status"] == "published"

    resp = client.patch(
        f"/api/documents/{doc_id}/review",
        json={"review_status": "rejected", "review_note": "Superseded by the 2026 DAE circular"},
        headers={"X-Workspace-Id": ws_id},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["review_status"] == "rejected"
    assert body["review_note"] == "Superseded by the 2026 DAE circular"
    assert body["reviewed_at"] is not None

    resp = client.patch(
        f"/api/documents/{doc_id}/review",
        json={"review_status": "bogus"},
        headers={"X-Workspace-Id": ws_id},
    )
    assert resp.status_code == 400


async def test_retrieval_excludes_rejected_documents(db_session):
    ws_id = f"ws-{uuid.uuid4()}"
    kb_id = f"kb-{uuid.uuid4()}"
    db_session.add(KnowledgeBase(id=kb_id, workspace_id=ws_id, name="KB"))
    published = Document(
        id=f"doc-{uuid.uuid4()}", workspace_id=ws_id, knowledge_base_id=kb_id,
        title="Published irrigation guide", status="ready", review_status="published",
    )
    rejected = Document(
        id=f"doc-{uuid.uuid4()}", workspace_id=ws_id, knowledge_base_id=kb_id,
        title="Rejected irrigation guide", status="ready", review_status="rejected",
    )
    db_session.add_all([published, rejected])
    for doc, text in (
        (published, "irrigate boro rice with alternate wetting and drying"),
        (rejected, "irrigate boro rice only with continuous flooding"),
    ):
        db_session.add(DocumentChunk(
            id=f"chunk-{uuid.uuid4()}", workspace_id=ws_id, knowledge_base_id=kb_id,
            document_id=doc.id, chunk_index=0, text=text, search_text=text,
        ))
    await db_session.commit()

    hits = await retrieve_chunks(
        db_session, workspace_id=ws_id, knowledge_base_ids=[kb_id],
        query="irrigate boro rice", method="bm25", top_k=10,
    )
    titles = {h.document_title for h in hits}
    assert "Published irrigation guide" in titles
    assert "Rejected irrigation guide" not in titles


def test_farmer_feedback_loop(spine, db_session):
    client, holder = spine
    ws_id = _workspace_id(client)
    resp = client.post("/api/feedback", json={
        "query": "আমার ধানে কী সার দেব?",
        "answer": "Split urea into three applications.",
        "rating": "down",
        "reason": "not_local",
        "comment": "This ignores Aman season.",
        "sources": [{"chunk_id": "c1", "title": "Rice guide", "score": 0.8}],
    })
    assert resp.status_code == 201, resp.text
    feedback_id = resp.json()["id"]

    resp = client.get("/api/feedback?rating=down&status=open", headers={"X-Workspace-Id": ws_id})
    assert resp.status_code == 200, resp.text
    items = resp.json()["feedback"]
    assert any(item["id"] == feedback_id for item in items)
    item = next(item for item in items if item["id"] == feedback_id)
    assert item["sources"][0]["title"] == "Rice guide"
    assert item["user_id"] == holder["user_id"]

    resp = client.patch(
        f"/api/feedback/{feedback_id}", json={"status": "resolved"},
        headers={"X-Workspace-Id": ws_id},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved"


def test_feedback_rejects_unknown_rating(spine):
    client, _ = spine
    resp = client.post("/api/feedback", json={"query": "q", "rating": "meh"})
    assert resp.status_code == 400


async def test_worker_requeues_expired_jobs(db_session):
    from app.jobs.worker import JOB_LEASE_SECONDS, requeue_expired_jobs

    ws_id = f"ws-{uuid.uuid4()}"
    stale_at = datetime.now(timezone.utc) - timedelta(seconds=JOB_LEASE_SECONDS + 60)
    retryable = IngestionJob(
        id=f"job-{uuid.uuid4()}", workspace_id=ws_id, job_type="ingest",
        status="running", attempts=0, max_attempts=3, started_at=stale_at,
    )
    exhausted = IngestionJob(
        id=f"job-{uuid.uuid4()}", workspace_id=ws_id, job_type="ingest",
        status="running", attempts=3, max_attempts=3, started_at=stale_at,
    )
    db_session.add_all([retryable, exhausted])
    await db_session.commit()

    await requeue_expired_jobs(db_session)

    refreshed = {
        j.id: j
        for j in (
            await db_session.execute(
                select(IngestionJob).where(IngestionJob.id.in_([retryable.id, exhausted.id]))
            )
        ).scalars().all()
    }
    assert refreshed[retryable.id].status == "pending"
    assert refreshed[retryable.id].started_at is None
    assert refreshed[exhausted.id].status == "failed"
