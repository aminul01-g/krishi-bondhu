"""Context-aware KB selection for farmer retrieval (mission six, I-05).

Pure-helper tests: season/region/crop spine tags filter the KB set, with
graceful widening so filtering can never empty a usable corpus.
"""

from app.intelligence.orchestrator import filter_kb_ids_by_context
from app.intelligence.schemas import FarmerContext


def _ctx(district=None, season=None, crops=None):
    return FarmerContext(district=district, season=season, crops=crops or [])


META = {
    "kb-rabi-rangpur": {"region": "Rangpur", "season": "Rabi", "crop_tags": ["rice"]},
    "kb-kharif-national": {"region": "Bangladesh", "season": "Kharif-II", "crop_tags": []},
    "kb-untagged": {"region": None, "season": None, "crop_tags": []},
    "kb-wheat": {"region": "Khulna", "season": "Rabi", "crop_tags": ["wheat"]},
}


def test_season_and_region_prefer_matching_kbs():
    out = filter_kb_ids_by_context(list(META), META, _ctx(district="Rangpur", season="Rabi"))
    assert "kb-rabi-rangpur" in out
    assert "kb-untagged" in out  # untagged always matches
    assert "kb-kharif-national" not in out  # wrong season
    assert "kb-wheat" not in out  # wrong region


def test_national_kb_matches_any_district_when_season_matches():
    out = filter_kb_ids_by_context(list(META), META, _ctx(district="Dinajpur", season="Kharif-II"))
    assert "kb-kharif-national" in out


def test_crop_tags_filter_when_farmer_crops_known():
    out = filter_kb_ids_by_context(
        list(META), META, _ctx(district="Rangpur", season="Rabi", crops=["rice"])
    )
    assert "kb-wheat" not in out
    assert "kb-rabi-rangpur" in out


def test_graceful_widening_when_nothing_matches():
    tagged = {k: v for k, v in META.items() if k != "kb-untagged"}
    out = filter_kb_ids_by_context(list(tagged), tagged, _ctx(district="Nowhere", season="Monsoon-X"))
    assert out == list(tagged)


def test_no_context_is_identity():
    assert filter_kb_ids_by_context(list(META), META, None) == list(META)
    assert filter_kb_ids_by_context([], META, _ctx(season="Rabi")) == []


def test_case_insensitive_matching():
    out = filter_kb_ids_by_context(list(META), META, _ctx(district="rangpur", season="rabi"))
    assert "kb-rabi-rangpur" in out
