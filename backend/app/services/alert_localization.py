"""Bengali localization for the deterministic alert templates.

The agronomy risk engine emits a small, fixed set of English recommendation
strings. This module maps exactly those templates to reviewed Bengali copy.
It is a lookup, not a translation model: an unknown string falls back to a
safe generic advisory and is logged, so English can never leak into the
farmer's Bengali surface unnoticed.
"""
from __future__ import annotations

import logging

logger = logging.getLogger("alert_localization")

_BENGALI_BY_TEMPLATE: dict[str, str] = {
    # AgronomyService.evaluate_risk -> disease
    "Increase scouting; consider need-based fungicide only above threshold.":
        "ক্ষেত নিয়মিত পরিদর্শন বাড়ান; রোগের ঝুঁকি বেশি হলে প্রয়োজনে ছত্রাকনাশক ব্যবহার করুন।",
    "Monitor; conditions mildly favorable.":
        "আবহাওয়া মাঝারি অনুকূল — ফসল নজরে রাখুন।",
    # -> drought
    "Schedule irrigation; soil depletion approaching management threshold.":
        "মাটির পানি কমছে — পরিকল্পনা অনুযায়ী সেচ দিন।",
    "Adequate soil moisture.":
        "মাটিতে পর্যাপ্ত পানি আছে।",
    # -> pest
    "Set pheromone traps; conserve natural enemies; spray only above threshold.":
        "ফেরোমন ফাঁদ লাগান; উপকারী পোকা সংরক্ষণ করুন; আক্রমণ বেশি হলে তবেই কীটনাশক দিন।",
    "Low pest pressure expected; routine monitoring.":
        "পোকার ঝুঁকি কম — নিয়মিত নজর রাখুন।",
    # AlertService rainfall guard
    "Heavy Rainfall: Risk of soil erosion and fungal root rot. Avoid nitrogen application today.":
        "ভারী বৃষ্টির সম্ভাবনা: মাটি ক্ষয় ও শিকড় পচা রোগের ঝুঁকি। আজ ইউরিয়া প্রয়োগ করবেন না।",
}

_FALLBACK_BN = (
    "আবহাওয়ার আধারে ফসল নিয়মিত পর্যবেক্ষণ করুন "
    "এবং স্থানীয় কৃষি সম্প্রসারণ কর্মকর্তার পরামর্শ নিন।"
)


def localize_alert(text: str) -> str:
    """Return reviewed Bengali copy for a known template, else a safe fallback."""
    cleaned = (text or "").strip()
    if not cleaned:
        return _FALLBACK_BN
    translated = _BENGALI_BY_TEMPLATE.get(cleaned)
    if translated:
        return translated
    logger.warning("Unlocalized alert template (showing generic Bengali fallback): %s", cleaned[:200])
    return _FALLBACK_BN
