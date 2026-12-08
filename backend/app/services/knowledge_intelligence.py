"""Knowledge intelligence over knowledge-base chunks (mission six, Slice D).

Two deterministic, explainable analyses over an already-ingested corpus:

1. **Contradiction candidates** — numeric recommendations (doses, rates,
   spacings, percentages) for the same crop + topic + unit-family that
   disagree across *different documents* by a large factor. These are
   flagged for expert review with the exact supporting snippets; the system
   never asserts which value is right. Different seasons/regions can
   legitimately recommend different rates, which is exactly why a human
   curator — not this heuristic — makes the final call.

2. **Coverage gaps** — a crop x topic taxonomy (fertilizer, irrigation,
   spacing/seed rate, pest, disease, harvest…). For the crops in scope
   (KB crop tags, else crops detected in the corpus) it reports which
   topics have zero supporting chunks.

Plus ``detect_question_gaps`` for evaluation/feedback question lists:
questions whose retrieval returned nothing (or only zero-score hits) are
knowledge-gap candidates, joining the farmer-feedback loop instead of
being silently dropped.

Everything here is pure and unit-tested; no LLM is involved, so every
flag is traceable to the chunks that produced it.
"""

from __future__ import annotations

import re
from collections import defaultdict

CROP_TERMS: dict[str, list[str]] = {
    "rice": ["rice", "paddy", "ধান"],
    "wheat": ["wheat", "গম"],
    "maize": ["maize", "corn", "ভুট্টা"],
    "jute": ["jute", "পাট"],
    "potato": ["potato", "আলু"],
    "mustard": ["mustard", "সরিষা"],
    "lentil": ["lentil", "মসুর"],
    "chickpea": ["chickpea", "ছোলা"],
    "sugarcane": ["sugarcane", "আখ"],
    "cotton": ["cotton", "তুলা"],
    "onion": ["onion", "পেঁয়াজ"],
    "chili": ["chili", "chilli", "মরিচ"],
}

TOPIC_TERMS: dict[str, list[str]] = {
    "fertilizer": ["urea", "fertilizer", "fertiliser", "npk", "dap", "tsp", "সার"],
    "irrigation": ["irrigation", "irrigate", "সেচ", "watering", "standing water"],
    "spacing_seed_rate": ["spacing", "seed rate", "seedling", "planting distance", "বীজের হার", "ঘনত্ব"],
    "pest": ["pest", "borer", "planthopper", "পোকা", "pheromone"],
    "disease": ["disease", "blight", "blast", "রোগ", "wilt", "rot"],
    "harvest": ["harvest", "ফসল কাটা", "maturity"],
    "pesticide": ["insecticide", "pesticide", "fungicide", "spray", "কীটনাশক"],
}

# unit token -> (unit family, multiplier to the family base unit)
_UNIT_FAMILY = {
    "kg": ("mass_kg", 1.0), "g": ("mass_kg", 0.001), "ton": ("mass_kg", 1000.0),
    "t": ("mass_kg", 1000.0), "mg": ("mass_kg", 1e-6),
    "%": ("percent", 1.0),
    "cm": ("length_cm", 1.0), "mm": ("length_cm", 0.1),
    "ml": ("volume_ml", 1.0), "l": ("volume_ml", 1000.0),
    "litre": ("volume_ml", 1000.0), "liter": ("volume_ml", 1000.0), "litres": ("volume_ml", 1000.0),
}
_NUMBER_UNIT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(kg|mg|ml|cm|mm|gm|ton|litres?|liters?|g|t|l|%)\b", re.IGNORECASE
)

# Spread at/above which two numeric recommendations count as a candidate
# contradiction (max/min ratio). 1.5x avoids flagging rounding/context noise.
CONTRADICTION_RATIO = 1.5


def _contains_any(text_lower: str, terms: list[str]) -> bool:
    return any(term in text_lower for term in terms)


def _chunk_label(chunk: dict) -> dict:
    return {
        "chunk_id": chunk.get("chunk_id") or chunk.get("id"),
        "document_id": chunk.get("document_id"),
        "document_title": chunk.get("document_title") or chunk.get("title"),
    }


def extract_claims(chunks: list[dict]) -> list[dict]:
    """Extract (crop, topic, value, unit-family) numeric claims from chunks."""
    claims: list[dict] = []
    for chunk in chunks or []:
        text = chunk.get("text") or ""
        if not text:
            continue
        lower = text.lower()
        crops = [c for c, terms in CROP_TERMS.items() if _contains_any(lower, terms)]
        topics = [t for t, terms in TOPIC_TERMS.items() if _contains_any(lower, terms)]
        if not crops or not topics:
            continue
        label = _chunk_label(chunk)
        for match in _NUMBER_UNIT_RE.finditer(text):
            raw_value = float(match.group(1))
            unit_token = match.group(2).lower()
            if unit_token == "gm":
                unit_token = "g"
            family, multiplier = _UNIT_FAMILY[unit_token]
            snippet = text[max(0, match.start() - 60): match.end() + 60].strip()
            for crop in crops:
                for topic in topics:
                    claims.append({
                        **label,
                        "crop": crop,
                        "topic": topic,
                        "value": round(raw_value * multiplier, 6),
                        "raw_value": raw_value,
                        "raw_unit": unit_token,
                        "unit_family": family,
                        "snippet": snippet,
                    })
    return claims


def detect_contradictions(chunks: list[dict], *, ratio: float = CONTRADICTION_RATIO) -> list[dict]:
    """Flag cross-document numeric disagreements for expert review."""
    claims = extract_claims(chunks)
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for claim in claims:
        groups[(claim["crop"], claim["topic"], claim["unit_family"])].append(claim)

    candidates: list[dict] = []
    for (crop, topic, family), items in sorted(groups.items()):
        doc_ids = {i["document_id"] or i["document_title"] for i in items}
        values = sorted({i["value"] for i in items})
        if len(doc_ids) < 2 or len(values) < 2:
            continue
        lo, hi = values[0], values[-1]
        if lo <= 0 or (hi / lo) < ratio:
            continue
        candidates.append({
            "crop": crop,
            "topic": topic,
            "unit_family": family,
            "spread_ratio": round(hi / lo, 4),
            # Representative claim per distinct value (first seen), with
            # full provenance so a curator can inspect both sides.
            "claims": _representative_claims(items),
            "status": "candidate_needs_expert_review",
            "note": "Numeric recommendations disagree across documents. This is a "
                    "review candidate, not a verdict: region, season, variety, or "
                    "document age may explain the difference.",
        })
    return candidates


def _representative_claims(items: list[dict]) -> list[dict]:
    seen: dict[float, dict] = {}
    for item in items:
        seen.setdefault(item["value"], item)
    return [
        {
            "value": c["value"],
            "raw_value": c["raw_value"],
            "raw_unit": c["raw_unit"],
            "chunk_id": c["chunk_id"],
            "document_id": c["document_id"],
            "document_title": c["document_title"],
            "snippet": c["snippet"],
        }
        for c in sorted(seen.values(), key=lambda c: c["value"])
    ]


def coverage_gaps(
    chunks: list[dict], *, scope_crops: list[str] | None = None
) -> dict:
    """Report crop x topic cells with zero supporting chunks."""
    present: dict[str, set[str]] = defaultdict(set)
    detected: set[str] = set()
    for chunk in chunks or []:
        lower = (chunk.get("text") or "").lower()
        crops = [c for c, terms in CROP_TERMS.items() if _contains_any(lower, terms)]
        topics = [t for t, terms in TOPIC_TERMS.items() if _contains_any(lower, terms)]
        detected.update(crops)
        for crop in crops:
            present[crop].update(topics)

    scoped = [c for c in (scope_crops or []) if c in CROP_TERMS] or sorted(detected)
    gaps = []
    for crop in scoped:
        have = present.get(crop, set())
        missing = [t for t in TOPIC_TERMS if t not in have]
        gaps.append({
            "crop": crop,
            "topics_present": sorted(have),
            "topics_missing": missing,
        })
    return {
        "scoped_crops": scoped,
        "detected_crops": sorted(detected),
        "coverage": gaps,
        "taxonomy_topics": sorted(TOPIC_TERMS),
    }


def detect_question_gaps(questions: list[dict]) -> list[dict]:
    """Questions (from eval runs / farmer feedback) with no retrieval support.

    Each input item: {question, retrieved_count (or retrieved), top_score?}.
    """
    gaps = []
    for q in questions or []:
        count = q.get("retrieved_count")
        if count is None:
            retrieved = q.get("retrieved") or []
            count = len(retrieved)
        top = q.get("top_score")
        if count == 0 or (top is not None and float(top) <= 0):
            gaps.append({
                "question": q.get("question", ""),
                "reason": "no_retrieved_evidence" if count == 0 else "zero_top_retrieval_score",
                "source_ref": q.get("source_ref"),
            })
    return gaps


def analyze_knowledge(chunks: list[dict], *, scope_crops: list[str] | None = None) -> dict:
    """Full knowledge-intelligence report for one knowledge base."""
    contradictions = detect_contradictions(chunks)
    coverage = coverage_gaps(chunks, scope_crops=scope_crops)
    missing_total = sum(len(g["topics_missing"]) for g in coverage["coverage"])
    return {
        "contradictions": contradictions,
        "coverage": coverage,
        "summary": {
            "chunk_count": len(chunks or []),
            "contradiction_candidates": len(contradictions),
            "missing_topic_cells": missing_total,
            "scoped_crops": coverage["scoped_crops"],
        },
    }
