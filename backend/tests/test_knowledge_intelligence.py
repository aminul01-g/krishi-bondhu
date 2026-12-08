"""Knowledge intelligence (mission six, Slice D): contradiction candidates,
coverage gaps, question gaps — pure logic + workspace-scoped endpoint.
"""

import pytest
from sqlalchemy import select

from app.core.dependencies import get_current_user
from app.main import app
from app.models.db_models import User
from app.models.platform_models import IngestionJob
from app.services.knowledge_intelligence import (
    analyze_knowledge,
    coverage_gaps,
    detect_contradictions,
    detect_question_gaps,
    extract_claims,
)


def _chunk(text, doc_id="d1", title="Doc 1", cid="c1"):
    return {"chunk_id": cid, "document_id": doc_id, "document_title": title, "text": text}


def test_extract_claims_normalizes_units():
    claims = extract_claims([_chunk("For rice fertilizer, apply urea 500 g per decimal and 2 ton per acre.")])
    families = {(c["crop"], c["topic"], c["unit_family"]) for c in claims}
    assert ("rice", "fertilizer", "mass_kg") in families
    values = {c["value"] for c in claims if c["unit_family"] == "mass_kg"}
    assert 0.5 in values and 2000.0 in values


def test_contradiction_across_documents_flagged_with_provenance():
    chunks = [
        _chunk("Rice fertilizer: apply urea 50 kg per acre in three splits.", "d1", "Guide A", "c1"),
        _chunk("Rice fertilizer: apply urea 120 kg per acre in three splits.", "d2", "Guide B", "c2"),
    ]
    out = detect_contradictions(chunks)
    assert len(out) == 1
    c = out[0]
    assert c["crop"] == "rice" and c["topic"] == "fertilizer"
    assert c["status"] == "candidate_needs_expert_review"
    assert [cl["value"] for cl in c["claims"]] == [50.0, 120.0]
    assert {cl["document_title"] for cl in c["claims"]} == {"Guide A", "Guide B"}


def test_no_contradiction_within_one_document_or_small_spread():
    same_doc = [
        _chunk("Rice fertilizer urea 50 kg.", "d1", "A", "c1"),
        _chunk("Rice fertilizer urea 130 kg.", "d1", "A", "c2"),
    ]
    assert detect_contradictions(same_doc) == []
    close_values = [
        _chunk("Rice fertilizer urea 50 kg.", "d1", "A", "c1"),
        _chunk("Rice fertilizer urea 60 kg.", "d2", "B", "c2"),
    ]
    assert detect_contradictions(close_values) == []


def test_coverage_gaps_report_missing_topics_for_scoped_crop():
    chunks = [_chunk("Rice pest management: pheromone traps for stem borer.", "d1")]
    cov = coverage_gaps(chunks, scope_crops=["rice"])
    row = cov["coverage"][0]
    assert row["crop"] == "rice"
    assert "pest" in row["topics_present"]
    assert "fertilizer" in row["topics_missing"]
    assert "harvest" in row["topics_missing"]


def test_question_gaps():
    gaps = detect_question_gaps([
        {"question": "rice blast?", "retrieved_count": 0},
        {"question": "urea dose?", "retrieved_count": 3, "top_score": 2.1},
        {"question": "mystery crop?", "retrieved": [], "source_ref": "fb-1"},
    ])
    assert [g["question"] for g in gaps] == ["rice blast?", "mystery crop?"]
    assert gaps[1]["source_ref"] == "fb-1"


def test_analyze_empty_kb_is_safe():
    report = analyze_knowledge([])
    assert report["summary"]["chunk_count"] == 0
    assert report["contradictions"] == []


# --- Endpoint (workspace-scoped, real ingestion via Mock provider) --------

@pytest.fixture()
def studio(test_client, db_session):
    import uuid

    base = 2000 + (uuid.uuid4().int % 900000)
    u1 = User(id=base, username=f"ki_owner_{base}", hashed_password="x", external_id=f"ext-{base}")
    db_session.add_all([u1])
    holder = {"user_id": u1.id}

    def _current_user():
        uid = holder["user_id"]
        return User(id=uid, username=f"ki_user_{uid}", hashed_password="x", external_id=f"ext-{uid}")

    app.dependency_overrides[get_current_user] = _current_user
    yield test_client, holder


async def _process_job(db_session, job_id):
    from app.jobs.worker import process_job

    job = (await db_session.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalars().one()
    return await process_job(db_session, job)


@pytest.mark.asyncio
async def test_kb_intelligence_endpoint(studio, db_session):
    client, holder = studio
    ws_id = client.get("/api/workspaces").json()["workspaces"][0]["id"]
    headers = {"X-Workspace-Id": ws_id}

    r = client.post("/api/providers", json={"name": "Mock", "provider_type": "mock", "is_default": True}, headers=headers)
    provider_id = r.json()["id"]
    r = client.post("/api/models", json={
        "provider_connection_id": provider_id, "model_id": "mock-embed",
        "display_name": "Mock Embed", "role": "embedding", "embedding_dim": 64, "is_default": True,
    }, headers=headers)
    embed_id = r.json()["id"]

    r = client.post("/api/knowledge-bases", json={
        "name": "KI Test KB", "embedding_model_config_id": embed_id, "crop_tags": ["rice"],
    }, headers=headers)
    assert r.status_code == 201, r.text
    kb_id = r.json()["id"]

    for title, text in [
        ("Guide A", "Rice fertilizer guide. Apply urea 50 kg per acre in three splits for rice."),
        ("Guide B", "Rice fertilizer guide. Apply urea 120 kg per acre in three splits for rice."),
    ]:
        r = client.post(f"/api/knowledge-bases/{kb_id}/documents/upload",
                        files={"file": (f"{title}.txt", text.encode(), "text/plain")}, headers=headers)
        assert r.status_code == 201, r.text
        assert await _process_job(db_session, r.json()["job"]["id"]) is True

    r = client.get(f"/api/knowledge-bases/{kb_id}/intelligence", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["knowledge_base_id"] == kb_id
    assert body["summary"]["contradiction_candidates"] >= 1
    flagged = [c for c in body["contradictions"] if c["crop"] == "rice" and c["topic"] == "fertilizer"]
    assert flagged, body["contradictions"]
    assert {cl["document_title"] for cl in flagged[0]["claims"]} == {"Guide A.txt", "Guide B.txt"}
    assert body["coverage"]["coverage"][0]["crop"] == "rice"

    # Unknown KB in this workspace -> 404, never another workspace's data.
    r = client.get("/api/knowledge-bases/does-not-exist/intelligence", headers=headers)
    assert r.status_code == 404
