from app.services.agricultural_safety import (
    guard_advice,
    helpline_number,
    mark_uncertain_diagnosis,
    mentions_chemical_treatment,
)


def test_chemical_advice_gets_safety_notice():
    text = "Spray chlorpyrifos 2 ml per litre on the paddy."
    guarded = guard_advice(text)
    assert guarded.startswith(text)
    assert "16123" in guarded
    assert "gloves" in guarded.lower()


def test_non_chemical_text_is_untouched():
    text = "Irrigate in the morning and check the soil moisture."
    assert guard_advice(text) == text


def test_bengali_notice_for_bengali_language():
    guarded = guard_advice("কীটনাশক স্প্রে করুন", "bn")
    assert "১৬১২৩" in guarded


def test_guard_is_idempotent():
    once = guard_advice("Apply urea fertilizer")
    twice = guard_advice(once)
    assert once == twice


def test_mentions_chemical_treatment():
    assert mentions_chemical_treatment("apply pesticide")
    assert not mentions_chemical_treatment("water the field")
    assert not mentions_chemical_treatment("")


def test_uncertain_diagnosis_prefix():
    marked = mark_uncertain_diagnosis("Leaf spot detected.")
    assert marked.startswith("Note:")
    assert "not a confirmed diagnosis" in marked
    assert mark_uncertain_diagnosis(marked) == marked


def test_helpline_is_single_number():
    assert helpline_number() == "16123"
