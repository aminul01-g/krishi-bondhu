#!/usr/bin/env python3
"""Offline retrieval ablation over the built-in starter corpus.

Question: on realistic Bengali/English/mixed Bangladesh-agriculture
questions, how do keyword overlap, BM25, and an RRF hybrid of the two
compare (hit rate / Recall@K / Precision@K / MRR / NDCG@K)? The dense
(semantic) leg is attempted through the same RetrievalLayer the farmer
chat uses; if the embedding model is unavailable in this environment the
leg is recorded as unavailable *with the reason* — never substituted or
faked.

Insufficient-evidence items (no expected documents) are reported
separately as an any-hit rate: returning *anything* for them is a
false-positive retrieval that the evidence gate (Slice A) must then catch.

Usage (from backend/):
    .venv/bin/python scripts/run_retrieval_ablation.py [--top-k 4] [--out PATH]

Output: JSON results file (default docs/experiments/retrieval_ablation_<date>.json
under the repo root) + a human-readable table on stdout. Historical
experiment files are never overwritten unless --out points at them
explicitly; the default name is date-stamped.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.intelligence.knowledge_corpus import CORPUS  # noqa: E402
from app.intelligence.retrieval import RetrievalLayer  # noqa: E402
from app.rag import metrics as metrics_mod  # noqa: E402
from app.rag.eval_dataset import load_bengali_dataset  # noqa: E402
from app.rag.retrieval import _rrf, bm25_scores, tokenize  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def keyword_ranking(layer: RetrievalLayer, query: str) -> list[int]:
    """Indices ordered by the farmer layer's keyword overlap (score > 0)."""
    sources = layer._keyword_retrieve(query, k=len(CORPUS))
    by_id = {d.id: i for i, d in enumerate(CORPUS)}
    return [by_id[s.id] for s in sources]


def bm25_ranking(query: str) -> list[int]:
    q_tokens = tokenize(query)
    docs_tokens = [tokenize(f"{d.title} {d.text} {' '.join(d.tags or [])}") for d in CORPUS]
    scores = bm25_scores(q_tokens, docs_tokens)
    order = sorted(range(len(CORPUS)), key=lambda i: -scores[i])
    return [i for i in order if scores[i] > 0]


def semantic_ranking(layer: RetrievalLayer, query: str) -> list[int]:
    """Indices from the semantic layer; raises if embeddings unavailable."""
    layer._ensure_embeddings()
    if layer._emb is None:
        raise RuntimeError("embedding model unavailable (see RetrievalLayer warning)")
    sources = layer._semantic_retrieve(query, k=len(CORPUS))
    by_id = {d.id: i for i, d in enumerate(CORPUS)}
    return [by_id[s.id] for s in sources]


def evaluate(methods: dict, dataset: dict, top_k: int) -> dict:
    items = dataset["items"]
    results: dict[str, dict] = {}
    for name, rank_fn in methods.items():
        per_item = []
        insufficient_any_hit = 0
        insufficient_total = 0
        by_category: dict[str, list[dict]] = defaultdict(list)
        for item in items:
            try:
                ranking = rank_fn(item["question"])[:top_k]
            except Exception as exc:  # leg-level failure recorded once, below
                raise RuntimeError(f"{name}: {exc}") from exc
            retrieved_ids = [CORPUS[i].id for i in ranking]
            expected = item.get("expected_document_ids") or []
            if not expected:
                insufficient_total += 1
                insufficient_any_hit += 1 if retrieved_ids else 0
                continue
            # Doc-level retrieval: retrieved doc ids go in the chunk-id slot
            # and expectations in the chunk-expectation slot (metrics treat
            # a match in either slot as relevant; doc ids here are the units).
            m = metrics_mod.retrieval_metrics_for_item(
                retrieved_ids, [None] * len(retrieved_ids), expected, []
            )
            m["item_id"] = item["id"]
            m["category"] = item.get("category")
            per_item.append(m)
            by_category[item.get("category")].append(m)
        results[name] = {
            "aggregate": metrics_mod.aggregate(per_item),
            "per_category": {
                cat: metrics_mod.aggregate(rows) for cat, rows in sorted(by_category.items())
            },
            "insufficient_evidence_any_hit_rate": (
                round(insufficient_any_hit / insufficient_total, 4) if insufficient_total else None
            ),
            "insufficient_evidence_total": insufficient_total,
            "items": per_item,
        }
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--out", default=None)
    parser.add_argument("--include-semantic", action="store_true",
                        help="attempt the dense leg (default: attempt and record availability)")
    args = parser.parse_args()

    dataset = load_bengali_dataset()
    layer = RetrievalLayer()

    methods = {
        "keyword": lambda q: keyword_ranking(layer, q),
        "bm25": bm25_ranking,
    }

    def hybrid(q: str) -> list[int]:
        rankings = [r for r in (bm25_ranking(q), keyword_ranking(layer, q)) if r]
        fused = _rrf(rankings)
        return [i for i, _ in sorted(fused.items(), key=lambda kv: -kv[1])]

    methods["hybrid_bm25_keyword_rrf"] = hybrid

    unavailable: dict[str, str] = {}
    # Dense leg: attempt once; record honestly if this environment can't do it.
    try:
        semantic_ranking(layer, "rice water management")
        methods["semantic_dense"] = lambda q: semantic_ranking(layer, q)
    except Exception as exc:
        unavailable["semantic_dense"] = f"{type(exc).__name__}: {exc}"[:300]

    results = evaluate(methods, dataset, args.top_k)

    now = datetime.now(timezone.utc)
    report = {
        "experiment": "retrieval_ablation_starter_corpus",
        "generated_at": now.isoformat(),
        "dataset": {"name": dataset["name"], "version": dataset.get("version"),
                    "item_count": len(dataset["items"])},
        "corpus_size": len(CORPUS),
        "top_k": args.top_k,
        "unavailable_methods": unavailable,
        "methods": results,
        "notes": [
            "Dense semantic leg uses app.intelligence.retrieval.RetrievalLayer (multilingual MiniLM via embedding_service) when available; otherwise recorded unavailable.",
            "Insufficient-evidence items have no expected documents and are excluded from aggregate retrieval metrics; any-hit rate is reported separately.",
            "Reference answers in the dataset are starter-corpus-grounded and still require expert review before use as generation ground truth.",
        ],
    }

    out_path = args.out or os.path.join(
        REPO_ROOT, "docs", "experiments", f"retrieval_ablation_{now.date().isoformat()}.json"
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(f"Dataset: {dataset['name']} ({len(dataset['items'])} items) | corpus: {len(CORPUS)} docs | top_k={args.top_k}")
    for name, res in results.items():
        a = res["aggregate"]
        print(
            f"{name:24s} hit={a['retrieval_hit_rate']:.3f} recall={a['recall_at_k']:.3f} "
            f"prec={a['precision_at_k']:.3f} mrr={a['mean_reciprocal_rank']:.3f} "
            f"ndcg={a['mean_ndcg_at_k']:.3f} | insufficient any-hit={res['insufficient_evidence_any_hit_rate']}"
        )
    for name, reason in unavailable.items():
        print(f"{name:24s} UNAVAILABLE — {reason}")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
