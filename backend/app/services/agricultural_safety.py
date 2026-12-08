"""Safety guardrails for agricultural advice shown to farmers.

AI-generated advice about pesticides and fertilisers can cause crop loss or
harm to people if it is presented as certain or without handling guidance.
These helpers are deterministic post-processing: every AI answer that
mentions chemical treatment passes through :func:`guard_advice`, and every
image-based assessment through :func:`mark_uncertain_diagnosis`.
"""

from __future__ import annotations

import re

#: Terms that mean the answer may contain chemical treatment advice.
_CHEMICAL_TERMS = re.compile(
    r"(pesticide|insecticide|fungicide|herbicide|acaricide|rodenticide|fertilizer|"
    r"urea|tsp|mop|dap|spray|dose|dosage|"
    r"কীটনাশক|বালাইনাশক|ছত্রাকনাশক|ভেষজ|সার|ইউরিয়া|টিএসপি|এমওপি|ডিএপি|স্প্রে|মাত্রা)",
    re.IGNORECASE,
)

SAFETY_NOTICE_EN = (
    "\n\n---\nSafety notes (not a substitute for expert advice):\n"
    "- Confirm the diagnosis and the exact product/dose with a DAE agricultural officer "
    "or the Krishi Call Centre (16123) before applying anything.\n"
    "- Never exceed the dose on the product label; over-application can burn the crop "
    "and leave harmful residues.\n"
    "- Wear gloves, a mask and covered clothing while mixing and spraying; wash afterwards.\n"
    "- Respect the pre-harvest interval on the label before selling or eating the produce.\n"
    "- Keep children and animals away from treated fields."
)

SAFETY_NOTICE_BN = (
    "\n\n---\nনিরাপত্তা নির্দেশনা (বিশেষজ্ঞ পরামর্শের বিকল্প নয়):\n"
    "- কোনো কিছু ব্যবহারের আগে কৃষি সম্প্রসারণ অধিদপ্তরের কর্মকর্তা বা কৃষি কল সেন্টার (১৬১২৩) "
    "এর সাথে রোগ নির্ণয় ও সঠিক ঔষধ/মাত্রা নিশ্চিত করুন।\n"
    "- পণ্যের লেবেলের নির্ধারিত মাত্রার বেশি ব্যবহার করবেন না; অতিরিক্ত ব্যবহার ফসল পুড়িয়ে "
    "দিতে পারে এবং ক্ষতিকর অবশিষ্টাংশ রেখে যেতে পারে।\n"
    "- মিশ্রণ ও স্প্রে করার সময় গ্লাভস, মাস্ক ও সম্পূর্ণ পোশাক পরুন; পরে ভালোভাবে পরিষ্কার করুন।\n"
    "- ফসল বিক্রি বা খাওয়ার আগে লেবেলে লেখা ফসল-পূর্ব অপেক্ষার সময় মেনে চলুন।\n"
    "- স্প্রে করা জমি থেকে শিশু ও পশুদের দূরে রাখুন।"
)

_DIAGNOSIS_NOTE_EN = (
    "Note: this is an AI-assisted assessment, not a confirmed diagnosis. "
    "Please verify with an agricultural officer before treating the crop.\n\n"
)
_DIAGNOSIS_NOTE_BN = (
    "দ্রষ্টব্য: এটি একটি AI-সহায়ক অনুমান, নিশ্চিত রোগ নির্ণয় নয়। চিকিৎসা শুরুর আগে "
    "কৃষি কর্মকর্তার সাথে যাচাই করুন।\n\n"
)


def _is_bengali(language: str | None) -> bool:
    return bool(language) and str(language).lower().startswith("bn")


def mentions_chemical_treatment(text: str) -> bool:
    """True when *text* appears to discuss pesticides/fertilisers."""
    return bool(text) and bool(_CHEMICAL_TERMS.search(text))


def guard_advice(text: str, language: str | None = None) -> str:
    """Append handling and verification safety notes to chemical advice."""
    if not text or not mentions_chemical_treatment(text):
        return text
    notice = SAFETY_NOTICE_BN if _is_bengali(language) else SAFETY_NOTICE_EN
    if notice.strip() in text:  # already guarded
        return text
    return text + notice


def mark_uncertain_diagnosis(text: str, language: str | None = None) -> str:
    """Prefix an image-based assessment with an explicit uncertainty note."""
    if not text:
        return text
    note = _DIAGNOSIS_NOTE_BN if _is_bengali(language) else _DIAGNOSIS_NOTE_EN
    if text.startswith(note.strip()):
        return text
    return note + text


def helpline_number() -> str:
    """Single source of truth for the DAE Krishi Call Centre number."""
    return "16123"
