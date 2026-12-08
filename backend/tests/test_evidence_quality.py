"""Evidence-quality assessment + abstention wiring (mission six, Slice A).

Pure-logic tests for intelligence/evidence.py plus prompt-level tests that
the abstention instruction actually reaches the generation prompt.
"""

from app.intelligence.evidence import assess_evidence, cap_confidence
from app.intelligence.orchestrator import IntelligenceOrchestrator
from app.intelligence.schemas import FarmerContext, Source, ToolTrace


def _src(score, sid="s1"):
    return Source(id=sid, title="Doc", snippet="text", score=score)


def _tool(called=True, summary="ok", simulated=False):
    return ToolTrace(
        tool="weather",
        called=called,
        result_summary=summary if called else None,
        provenance={"source": "nasa_power", "simulated": simulated} if called else None,
    )


def test_no_sources_no_tools_is_none_and_abstains():
    ev = assess_evidence([], [])
    assert ev["level"] == "none"
    assert ev["should_abstain"] is True
    assert ev["source_count"] == 0


def test_strong_sources_no_abstention():
    ev = assess_evidence([_src(0.9), _src(0.8, "s2"), _src(0.7, "s3")], [_tool()])
    assert ev["level"] == "strong"
    assert ev["should_abstain"] is False
    assert ev["successful_tools"] == 1


def test_low_score_sources_are_weak_and_abstain_without_tools():
    ev = assess_evidence([_src(0.05)], [_tool(called=False, summary=None)])
    assert ev["level"] in ("weak", "none")
    assert ev["should_abstain"] is True


def test_weak_sources_with_successful_tool_do_not_abstain_but_stay_capped():
    ev = assess_evidence([_src(0.12)], [_tool()])
    # successful live tool evidence offsets weak retrieval
    assert ev["should_abstain"] is False
    assert cap_confidence(0.95, ev) <= 0.8


def test_simulated_data_caps_score():
    ev = assess_evidence([_src(0.95), _src(0.9, "s2"), _src(0.85, "s3")],
                         [_tool(simulated=True)])
    assert ev["score"] <= 0.7
    assert ev["simulated_data_used"] is True


def test_bm25_scale_scores_count_as_match_quality():
    # BM25 scores are unbounded; a normal match (>0.5) must not read as weak.
    ev = assess_evidence([_src(3.42), _src(2.1, "s2")], [])
    assert ev["level"] in ("moderate", "strong")
    assert ev["should_abstain"] is False


def test_confidence_caps_by_level():
    assert cap_confidence(0.9, {"level": "none"}) == 0.45
    assert cap_confidence(0.9, {"level": "weak"}) == 0.6
    assert cap_confidence(0.9, {"level": "moderate"}) == 0.8
    assert cap_confidence(0.9, {"level": "strong"}) == 0.9
    assert cap_confidence(0.9, None) == 0.9


def test_prompt_abstains_when_evidence_insufficient():
    ctx = FarmerContext(formatted="")
    ev = assess_evidence([], [])
    prompt = IntelligenceOrchestrator._build_prompt(
        "How do I treat blast in rice?", ctx, [], [], None, "en", ev
    )
    assert "EVIDENCE WARNING" in prompt
    assert "do not contain reliable evidence" in prompt or "must NOT invent" in prompt


def test_prompt_has_no_abstention_block_for_strong_evidence():
    ctx = FarmerContext(formatted="")
    sources = [_src(0.9)]
    ev = assess_evidence(sources, [_tool(), _tool()])
    prompt = IntelligenceOrchestrator._build_prompt(
        "Rice blast?", ctx, sources, [], None, "en", ev
    )
    assert "EVIDENCE WARNING" not in prompt
    assert "never invent doses" in prompt
