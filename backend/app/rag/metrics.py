"""Evaluation metrics.

Deterministic retrieval metrics are exact (hit rate, precision@k, recall@k,
MRR against expected chunk/document ids supplied in the dataset).

Answer-quality numbers here are transparent deterministic *proxies*
(token overlap with context/reference, citation presence) and are labeled
as proxies in every API response — they are not LLM-judge scores and are
never presented as faithfulness percentages from a judge model.
"""

from __future__ import annotations

import math
import re

from .retrieval import tokenize

METRIC_DEFINITIONS = {
    "retrieval_hit_rate": "Fraction of questions where at least one expected chunk/document appears in the retrieved set.",
    "recall_at_k": "Fraction of expected items retrieved within top-k (per question, averaged). Exact deterministic metric.",
    "precision_at_k": "Fraction of retrieved top-k items that are expected (per question, averaged). Exact deterministic metric.",
    "mean_reciprocal_rank": "Mean of 1/rank of the first expected item. Exact deterministic metric.",
    "ndcg_at_k": "Binary-relevance normalized discounted cumulative gain at k: relevant items ranked higher score more. Exact deterministic metric.",
    "citation_presence_rate": "Fraction of answers containing at least one [n] citation marker. Deterministic presence check, not a quality judge.",
    "answer_context_overlap_proxy": "Token-overlap (Jaccard-ish recall) between answer tokens and retrieved-context tokens. A labeled deterministic proxy, NOT LLM-judged faithfulness.",
    "answer_reference_overlap_proxy": "Token overlap between answer and the human reference answer. A labeled deterministic proxy, NOT an LLM judge score.",
    "avg_latency_ms": "Mean measured wall-clock latency of retrieval+generation calls in the run (only values actually measured).",
    "total_prompt_tokens_reported": "Sum of prompt tokens *only where the provider reported usage*; null when no provider reported it.",
}


def _ndcg_at_k(relevances: list[int], ideal_hits: int) -> float:
    """Binary NDCG@k. ``ideal_hits`` = number of relevant items that exist."""
    if ideal_hits <= 0 or not relevances:
        return 0.0
    dcg = sum(rel / math.log2(rank + 1) for rank, rel in enumerate(relevances, start=1) if rel)
    ideal = sum(1.0 / math.log2(rank + 1) for rank in range(1, min(ideal_hits, len(relevances)) + 1))
    return dcg / ideal if ideal else 0.0


def retrieval_metrics_for_item(retrieved_ids: list[str], retrieved_doc_ids: list[str | None],
                               expected_chunk_ids: list[str], expected_doc_ids: list[str]) -> dict:
    expected = set(expected_chunk_ids or [])
    expected_docs = set(expected_doc_ids or [])
    rank = None
    hits_at_k = 0
    for idx, (cid, did) in enumerate(zip(retrieved_ids, retrieved_doc_ids)):
        if cid in expected or (did is not None and did in expected_docs):
            hits_at_k += 1
            if rank is None:
                rank = idx + 1
    relevant_total = len(expected) + len(expected_docs)
    # recall denominator: expected items (chunks preferred; docs if no chunk ids given)
    denom = len(expected) if expected else len(expected_docs)
    matched = hits_at_k
    if expected and expected_docs:
        # count distinct expected chunks matched + docs matched without chunk expectations
        matched = len([c for c in retrieved_ids if c in expected]) + len(
            {d for d in retrieved_doc_ids if d in expected_docs and d not in expected}
        )
        denom = len(expected) + len(expected_docs)
    relevances = [
        1 if (cid in expected or (did is not None and did in expected_docs)) else 0
        for cid, did in zip(retrieved_ids, retrieved_doc_ids)
    ]
    return {
        "hit": 1.0 if rank else 0.0,
        "recall_at_k": (matched / denom) if denom else 0.0,
        "precision_at_k": (hits_at_k / len(retrieved_ids)) if retrieved_ids else 0.0,
        "reciprocal_rank": (1.0 / rank) if rank else 0.0,
        "ndcg_at_k": round(_ndcg_at_k(relevances, denom), 6),
        "relevant_total": relevant_total,
    }


def answer_proxies(answer: str, context_text: str, reference_answer: str | None) -> dict:
    a_tokens = set(tokenize(answer or ""))
    c_tokens = set(tokenize(context_text or ""))
    ctx_overlap = (len(a_tokens & c_tokens) / len(a_tokens)) if a_tokens else 0.0
    ref_overlap = None
    if reference_answer:
        r_tokens = set(tokenize(reference_answer))
        ref_overlap = (len(a_tokens & r_tokens) / len(r_tokens)) if r_tokens else 0.0
    return {
        "citation_present": bool(re.search(r"\[\d+\]", answer or "")),
        "answer_context_overlap_proxy": round(ctx_overlap, 6),
        "answer_reference_overlap_proxy": round(ref_overlap, 6) if ref_overlap is not None else None,
    }


def aggregate(item_results: list[dict]) -> dict:
    n = len(item_results)
    if n == 0:
        return {k: None for k in METRIC_DEFINITIONS}
    latencies = [r["latency_ms"] for r in item_results if isinstance(r.get("latency_ms"), (int, float))]
    prompt_tokens = [r["token_usage"]["prompt_tokens"] for r in item_results
                     if isinstance(r.get("token_usage"), dict) and isinstance(r["token_usage"].get("prompt_tokens"), (int, float))]
    return {
        "retrieval_hit_rate": sum(r.get("hit", 0.0) for r in item_results) / n,
        "recall_at_k": sum(r.get("recall_at_k", 0.0) for r in item_results) / n,
        "precision_at_k": sum(r.get("precision_at_k", 0.0) for r in item_results) / n,
        "mean_reciprocal_rank": sum(r.get("reciprocal_rank", 0.0) for r in item_results) / n,
        "mean_ndcg_at_k": sum(r.get("ndcg_at_k", 0.0) for r in item_results) / n,
        "citation_presence_rate": sum(1.0 for r in item_results if r.get("citation_present")) / n,
        "answer_context_overlap_proxy": sum(r.get("answer_context_overlap_proxy", 0.0) for r in item_results) / n,
        "answer_reference_overlap_proxy": (
            sum(r["answer_reference_overlap_proxy"] for r in item_results if r.get("answer_reference_overlap_proxy") is not None)
            / max(1, sum(1 for r in item_results if r.get("answer_reference_overlap_proxy") is not None))
        ),
        "avg_latency_ms": (sum(latencies) / len(latencies)) if latencies else None,
        "total_prompt_tokens_reported": sum(prompt_tokens) if prompt_tokens else None,
        "item_count": n,
        "metric_definitions": METRIC_DEFINITIONS,
    }
