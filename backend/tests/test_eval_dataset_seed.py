"""Bundled Bengali/English eval dataset + Studio seed endpoint (Slice E)."""

import re

import pytest

from app.core.dependencies import get_current_user
from app.intelligence.knowledge_corpus import CORPUS
from app.main import app
from app.models.db_models import User
from app.rag.eval_dataset import REQUIRED_CATEGORIES, dataset_categories, load_bengali_dataset

_BN_SCRIPT = re.compile(r"[\u0980-\u09FF]")


def test_dataset_loads_and_covers_required_categories():
    data = load_bengali_dataset()
    assert dataset_categories(data) >= REQUIRED_CATEGORIES
    assert len(data["items"]) >= 18


def test_expected_document_ids_exist_in_starter_corpus():
    corpus_ids = {d.id for d in CORPUS}
    for item in load_bengali_dataset()["items"]:
        for doc_id in item.get("expected_document_ids") or []:
            assert doc_id in corpus_ids, f"{item['id']} -> unknown doc {doc_id}"


def test_language_labels_match_scripts():
    for item in load_bengali_dataset()["items"]:
        has_bn = bool(_BN_SCRIPT.search(item["question"]))
        if item["language"] == "bn":
            assert has_bn, item["id"]
        if item["language"] == "en":
            assert not has_bn, item["id"]


def test_insufficient_items_expect_no_documents():
    for item in load_bengali_dataset()["items"]:
        if item["category"] == "insufficient_evidence":
            assert item["expected_document_ids"] == []


def test_multi_document_items_expect_at_least_two():
    multis = [i for i in load_bengali_dataset()["items"] if i["category"] == "multi_document"]
    assert multis and all(len(i["expected_document_ids"]) >= 2 for i in multis)


@pytest.fixture()
def studio(test_client, db_session):
    import uuid

    base = 3000 + (uuid.uuid4().int % 900000)
    u1 = User(id=base, username=f"seed_owner_{base}", hashed_password="x", external_id=f"ext-{base}")
    db_session.add_all([u1])
    holder = {"user_id": u1.id}

    def _current_user():
        uid = holder["user_id"]
        return User(id=uid, username=f"seed_user_{uid}", hashed_password="x", external_id=f"ext-{uid}")

    app.dependency_overrides[get_current_user] = _current_user
    yield test_client, holder


def test_seed_endpoint_is_idempotent(studio):
    client, holder = studio
    ws_id = client.get("/api/workspaces").json()["workspaces"][0]["id"]
    headers = {"X-Workspace-Id": ws_id}

    r = client.post("/api/evaluation-datasets/seed-bengali-agriculture", headers=headers)
    assert r.status_code == 201, r.text
    first = r.json()
    n_items = len(load_bengali_dataset()["items"])
    assert first["already_seeded"] is False
    assert first["seeded_items"] == n_items
    assert first["item_count"] == n_items

    r = client.post("/api/evaluation-datasets/seed-bengali-agriculture", headers=headers)
    assert r.status_code == 201, r.text
    second = r.json()
    assert second["already_seeded"] is True
    assert second["id"] == first["id"]

    r = client.get(f"/api/evaluation-datasets/{first['id']}/items?page_size=100", headers=headers)
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert len(items) == n_items
    assert {i["metadata"]["category"] for i in items} >= REQUIRED_CATEGORIES
