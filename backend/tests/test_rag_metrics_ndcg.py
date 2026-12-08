"""NDCG@K for retrieval evaluation (mission six, Slice C).

NDCG rewards ranking relevant chunks higher, which hit-rate/MRR alone do
not capture. All values here are exact deterministic computations.
"""

import math

from app.rag.metrics import METRIC_DEFINITIONS, aggregate, retrieval_metrics_for_item


def _item(retrieved, expected, doc_ids=None):
    return retrieval_metrics_for_item(
        retrieved, doc_ids or [None] * len(retrieved), expected, []
    )


def test_perfect_ranking_ndcg_is_one():
    m = _item(["a", "b", "c"], ["a", "b"])
    assert m["ndcg_at_k"] == 1.0
    assert m["recall_at_k"] == 1.0


def test_relevant_items_ranked_last_score_less():
    top = _item(["a", "b", "x", "y"], ["a", "b"])["ndcg_at_k"]
    last = _item(["x", "y", "a", "b"], ["a", "b"])["ndcg_at_k"]
    assert 0.0 < last < top == 1.0


def test_no_hits_ndcg_zero():
    m = _item(["x", "y"], ["a"])
    assert m["ndcg_at_k"] == 0.0
    assert m["hit"] == 0.0


def test_single_relevant_at_rank_two_matches_hand_computation():
    # DCG = 1/log2(3); IDCG (1 relevant exists) = 1/log2(2) = 1
    m = _item(["x", "a"], ["a"])
    assert m["ndcg_at_k"] == round(1 / math.log2(3), 6)
    assert m["reciprocal_rank"] == 0.5


def test_partial_recall_positions_matter():
    # both relevant found but one is 3rd: recall 1.0, NDCG < 1
    m = _item(["a", "x", "b"], ["a", "b"])
    assert m["recall_at_k"] == 1.0
    assert 0.8 < m["ndcg_at_k"] < 1.0


def test_doc_id_matches_count_as_relevant():
    m = retrieval_metrics_for_item(["c1"], ["docA"], [], ["docA"])
    assert m["ndcg_at_k"] == 1.0
    assert m["hit"] == 1.0


def test_no_expected_items_ndcg_zero_not_crash():
    m = _item(["a"], [])
    assert m["ndcg_at_k"] == 0.0


def test_aggregate_includes_mean_ndcg_and_definition():
    agg = aggregate([
        _item(["a"], ["a"]),
        _item(["x", "a"], ["a"]),
    ])
    assert agg["mean_ndcg_at_k"] == (1.0 + round(1 / math.log2(3), 6)) / 2
    assert "ndcg_at_k" in METRIC_DEFINITIONS
    assert agg["metric_definitions"]["ndcg_at_k"]
