"""Pure tests for the irrigation optimiser (no database, no FastAPI)."""

import pytest

from app.services.irrigation_optimizer import (
    MM_TO_LITRES_PER_HECTARE,
    OptimizerInput,
    RainDay,
    optimize_irrigation,
)

AWC = 100.0
MAD = 50.0


def run(etc, rain=(), initial=0.0, awc=AWC, mad_fraction=0.5, factor=0.8):
    return optimize_irrigation(
        OptimizerInput(
            etc_mm=tuple(etc),
            awc_mm=awc,
            initial_depletion_mm=initial,
            mad_fraction=mad_fraction,
            rain=tuple(rain),
            effective_rain_factor=factor,
        )
    )


def test_short_horizon_needs_no_water():
    plan = run([6.0] * 5)
    assert plan.total_irrigation_mm == 0.0
    assert all(day.irrigation_mm == 0 for day in plan.days)


def test_long_horizon_irrigates_and_respects_stress_threshold():
    plan = run([6.0] * 12)
    assert plan.total_irrigation_mm > 0
    for day in plan.days:
        assert day.depletion_after_mm <= MAD + 1e-6
    assert plan.peak_depletion_mm <= MAD + 1e-6


def test_optimizer_never_uses_more_than_naive_threshold_refill():
    plan = run([6.0] * 12)
    assert plan.total_irrigation_mm <= plan.naive_irrigation_mm + 1e-6
    assert plan.water_saved_mm >= 0.0
    assert 0.0 <= plan.saved_fraction <= 1.0


def test_rain_reduces_irrigation():
    dry = run([6.0] * 12)
    rainy = run([6.0] * 12, rain=[RainDay(1.0, 5.0)] * 12)
    assert rainy.total_irrigation_mm < dry.total_irrigation_mm


def test_heavy_rain_eliminates_irrigation():
    plan = run([2.0] * 7, rain=[RainDay(1.0, 30.0)] * 7)
    assert plan.total_irrigation_mm == 0.0


def test_uncertain_rain_is_discounted():
    certain = run([8.0] * 10, rain=[RainDay(1.0, 4.0)] * 10)
    unlikely = run([8.0] * 10, rain=[RainDay(0.25, 4.0)] * 10)
    assert unlikely.total_irrigation_mm >= certain.total_irrigation_mm


def test_zero_rain_factor_ignores_forecast():
    with_rain = run([8.0] * 10, rain=[RainDay(1.0, 10.0)] * 10, factor=0.0)
    without = run([8.0] * 10)
    assert with_rain.total_irrigation_mm == without.total_irrigation_mm


def test_already_stressed_soil_is_watered_immediately():
    plan = run([5.0] * 3, initial=80.0)
    assert plan.days[0].irrigation_mm > 0
    assert plan.days[0].depletion_after_mm <= MAD + 1e-6


def test_plan_is_deterministic():
    first = run([6.0] * 12, rain=[RainDay(0.5, 3.0)] * 12)
    second = run([6.0] * 12, rain=[RainDay(0.5, 3.0)] * 12)
    assert first == second


def test_litres_conversion():
    plan = run([6.0] * 12)
    assert plan.litres_per_hectare == pytest.approx(plan.total_irrigation_mm * MM_TO_LITRES_PER_HECTARE, rel=1e-6)


def test_to_dict_shape():
    payload = run([6.0] * 12).to_dict()
    assert len(payload["days"]) == 12
    assert payload["totalIrrigationMm"] >= 0
    assert "explanation" in payload and "peakDepletionMm" in payload


def test_custom_mad_fraction_changes_threshold():
    plan = run([6.0] * 12, mad_fraction=0.3)
    assert plan.mad_mm == pytest.approx(AWC * 0.3)
    assert plan.peak_depletion_mm <= plan.mad_mm + 1e-6


@pytest.mark.parametrize(
    "kwargs",
    [
        {"etc": []},
        {"etc": [-1.0]},
        {"etc": [5.0], "awc": 0.0},
        {"etc": [5.0], "mad_fraction": 0.0},
        {"etc": [5.0], "mad_fraction": 1.5},
        {"etc": [5.0], "factor": -0.1},
        {"etc": [5.0], "initial": -2.0},
    ],
)
def test_invalid_inputs_raise(kwargs):
    etc = kwargs.pop("etc")
    with pytest.raises(ValueError):
        run(etc, **kwargs)
