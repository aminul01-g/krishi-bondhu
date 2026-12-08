"""Evidence-quality assessment for farmer-facing answers.

The orchestrator previously reported a near-flat confidence (~0.6) no matter
what retrieval returned — including when semantic retrieval surfaced its
top-4 documents for a question the corpus cannot answer at all. That made
"confidence" decoration rather than signal.

This module scores the *evidence actually retrieved* (source scores, source
count, successful domain-tool calls, simulated-data flags) into an auditable
level. The level caps the reported confidence and drives an explicit
abstention instruction in the generation prompt: when evidence is
insufficient the model must say so in the farmer's language instead of
inventing agronomic advice.

Score-scale note (honest heuristic): source scores arrive on three different
scales — cosine similarity (semantic layer, roughly -1..1), keyword overlap
(0..1), and BM25 (unbounded, >0 means some term match). The buckets below are
deliberately coarse so they behave sanely across all three; individual
scores stay visible in the response for inspection.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional


def _top_score_quality(top: float) -> float:
    """Map a top source score (any of the three scales) to 0..1 quality."""
    if top >= 0.5:
        return 1.0
    if top >= 0.25:
        return 0.7
    if top >= 0.1:
        return 0.45
    if top > 0:
        return 0.2
    return 0.0


def assess_evidence(
    sources: Iterable[Any],
    tool_traces: Iterable[Any] = (),
) -> dict:
    """Assess retrieved evidence for one farmer question.

    ``sources`` are objects/dicts with a ``score``; ``tool_traces`` objects
    with ``called``/``result_summary``/``provenance`` (the intelligence
    layer's ToolTrace shape). Returns a JSON-serializable dict::

        {level, score, should_abstain, top_source_score, source_count,
         successful_tools, simulated_data_used, reasons}
    """
    sources = list(sources or ())
    scores: list[float] = []
    for s in sources:
        raw = s.get("score") if isinstance(s, dict) else getattr(s, "score", None)
        try:
            scores.append(float(raw or 0.0))
        except (TypeError, ValueError):
            scores.append(0.0)
    top = max(scores) if scores else 0.0

    good_tools = 0
    simulated = False
    for t in tool_traces or ():
        if isinstance(t, dict):
            called, summary, prov = t.get("called"), t.get("result_summary"), t.get("provenance")
        else:
            called = getattr(t, "called", False)
            summary = getattr(t, "result_summary", None)
            prov = getattr(t, "provenance", None)
        if called and summary:
            good_tools += 1
        if isinstance(prov, dict) and prov.get("simulated"):
            simulated = True

    reasons: list[str] = []
    if not sources:
        reasons.append("no sources retrieved from the knowledge corpus")
    elif top <= 0:
        reasons.append("retrieved sources have zero relevance score")
    elif _top_score_quality(top) < 0.5:
        reasons.append(f"top source score is low ({top:.2f})")

    quality = _top_score_quality(top) if sources else 0.0
    count_factor = min(len(sources), 3) / 3.0
    tool_factor = min(good_tools, 2) / 2.0
    score = 0.6 * quality + 0.2 * count_factor + 0.2 * tool_factor
    if simulated:
        score = min(score, 0.7)
        reasons.append("some live data is simulated/estimated")

    if score >= 0.65:
        level = "strong"
    elif score >= 0.45:
        level = "moderate"
    elif score >= 0.25:
        level = "weak"
    else:
        level = "none"

    should_abstain = level == "none" or (level == "weak" and good_tools == 0)
    if should_abstain:
        reasons.append("evidence is insufficient to support a grounded answer")

    return {
        "level": level,
        "score": round(float(score), 4),
        "should_abstain": bool(should_abstain),
        "top_source_score": round(float(top), 4) if scores else 0.0,
        "source_count": len(sources),
        "successful_tools": good_tools,
        "simulated_data_used": simulated,
        "reasons": reasons,
    }


# Confidence caps per evidence level: weak evidence can never yield a
# confident-looking number, whatever the context/tool bonuses add.
CONFIDENCE_CAPS = {"strong": 0.95, "moderate": 0.8, "weak": 0.6, "none": 0.45}


def cap_confidence(confidence: float, evidence: Optional[dict]) -> float:
    if not evidence:
        return confidence
    cap = CONFIDENCE_CAPS.get(str(evidence.get("level", "")), 0.95)
    return min(confidence, cap)
