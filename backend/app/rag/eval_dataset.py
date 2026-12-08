"""Loader for the bundled realistic Bangladesh agriculture eval dataset.

The dataset (``agri_eval_bn.json``) is the seed for the Evaluation Lab and
for the offline retrieval ablation (``scripts/run_retrieval_ablation.py``).
Expected document ids reference the built-in starter corpus; when seeding
a Studio workspace the items keep those ids as provenance unless the user
maps them to their own documents — the Studio seed endpoint stores the
category/language in item metadata so runs can be sliced by category.
"""

from __future__ import annotations

import json
import os

_DATASET_PATH = os.path.join(os.path.dirname(__file__), "agri_eval_bn.json")

REQUIRED_CATEGORIES = {
    "bengali",
    "english",
    "mixed_language",
    "insufficient_evidence",
    "conflicting_sources",
    "multi_document",
    "region_specific",
    "season_sensitive",
}


def load_bengali_dataset(path: str | None = None) -> dict:
    """Load and lightly validate the bundled eval dataset."""
    with open(path or _DATASET_PATH, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data.get("items") or []
    if not items:
        raise ValueError("Bundled eval dataset has no items")
    ids = [i.get("id") for i in items]
    if len(ids) != len(set(ids)):
        raise ValueError("Bundled eval dataset has duplicate item ids")
    for item in items:
        if not item.get("question"):
            raise ValueError(f"Eval item {item.get('id')} has no question")
    return data


def dataset_categories(data: dict) -> set[str]:
    return {i.get("category") for i in data.get("items", []) if i.get("category")}
