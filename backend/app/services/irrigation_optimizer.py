"""Water-minimising irrigation planning with uncertain rainfall.

The existing advisory tells a farmer *whether* the soil is below the stress
threshold. This module decides *how much and when* to irrigate over a short
horizon so that the crop never crosses the management-allowed depletion (MAD)
while using as little water as possible.

Formulation
-----------
Soil depletion (mm) evolves as::

    D[t+1] = clamp(D[t] + ETc[t] - effective_rain[t] - irrigation[t], 0, AWC)

and we require ``D[t+1] <= MAD`` for every day. Among all feasible schedules we
minimise, lexicographically, ``(total irrigation, peak depletion)``: least water
first, and among equal-water plans the one that keeps the soil wettest.

The search is an exact dynamic program over depletion states discretised at
1 mm, so it is deterministic and returns the globally optimal plan for the
discretisation - not a heuristic. Rainfall is uncertain, so forecast rain is
discounted by an ``effective_rain_factor`` (default 0.8) rather than assumed.

Everything is standard-library only and testable without a database.
"""

from __future__ import annotations

from dataclasses import dataclass, field

STATE_STEP_MM = 1.0
DEFAULT_MAD_FRACTION = 0.5
DEFAULT_EFFECTIVE_RAIN_FACTOR = 0.8
MM_TO_LITRES_PER_HECTARE = 10_000.0
_TOLERANCE = 1e-9


@dataclass(frozen=True)
class RainDay:
    """Forecast rain for one day: probability in [0, 1] and amount in mm."""

    probability: float
    amount_mm: float

    @property
    def expected_mm(self) -> float:
        return max(0.0, min(1.0, self.probability)) * max(0.0, self.amount_mm)


@dataclass(frozen=True)
class OptimizerInput:
    etc_mm: tuple[float, ...]
    awc_mm: float
    initial_depletion_mm: float = 0.0
    mad_fraction: float = DEFAULT_MAD_FRACTION
    rain: tuple[RainDay, ...] = field(default_factory=tuple)
    effective_rain_factor: float = DEFAULT_EFFECTIVE_RAIN_FACTOR


@dataclass(frozen=True)
class IrrigationDay:
    index: int
    et_c_mm: float
    effective_rain_mm: float
    irrigation_mm: float
    depletion_before_mm: float
    depletion_after_mm: float
    stress_threshold_mm: float

    @property
    def at_stress_threshold(self) -> bool:
        return self.depletion_after_mm >= self.stress_threshold_mm - _TOLERANCE


@dataclass(frozen=True)
class IrrigationPlan:
    days: tuple[IrrigationDay, ...]
    mad_mm: float
    awc_mm: float
    total_irrigation_mm: float
    naive_irrigation_mm: float
    water_saved_mm: float
    saved_fraction: float
    peak_depletion_mm: float
    litres_per_hectare: float
    explanation: str

    def to_dict(self) -> dict:
        return {
            "days": [
                {
                    "index": day.index,
                    "etCMm": round(day.et_c_mm, 2),
                    "effectiveRainMm": round(day.effective_rain_mm, 2),
                    "irrigationMm": round(day.irrigation_mm, 2),
                    "depletionBeforeMm": round(day.depletion_before_mm, 2),
                    "depletionAfterMm": round(day.depletion_after_mm, 2),
                    "atStressThreshold": day.at_stress_threshold,
                }
                for day in self.days
            ],
            "madMm": round(self.mad_mm, 2),
            "awcMm": round(self.awc_mm, 2),
            "totalIrrigationMm": round(self.total_irrigation_mm, 2),
            "naiveIrrigationMm": round(self.naive_irrigation_mm, 2),
            "waterSavedMm": round(self.water_saved_mm, 2),
            "savedFraction": round(self.saved_fraction, 4),
            "peakDepletionMm": round(self.peak_depletion_mm, 2),
            "litresPerHectare": round(self.litres_per_hectare, 1),
            "explanation": self.explanation,
        }


def _validate(data: OptimizerInput) -> None:
    if not data.etc_mm:
        raise ValueError("etc_mm must contain at least one day")
    if any(value < 0 for value in data.etc_mm):
        raise ValueError("ETc cannot be negative")
    if data.awc_mm <= 0:
        raise ValueError("awc_mm must be positive")
    if not 0 < data.mad_fraction <= 1:
        raise ValueError("mad_fraction must be in (0, 1]")
    if not 0 <= data.effective_rain_factor <= 1:
        raise ValueError("effective_rain_factor must be in [0, 1]")
    if data.initial_depletion_mm < 0:
        raise ValueError("initial_depletion_mm cannot be negative")


def _effective_rain(data: OptimizerInput, day: int) -> float:
    if day < len(data.rain):
        return data.rain[day].expected_mm * data.effective_rain_factor
    return 0.0


def _naive_water(data: OptimizerInput, mad: float) -> float:
    """Existing behaviour: refill fully whenever the threshold is crossed."""
    depletion = min(data.initial_depletion_mm, data.awc_mm)
    total = 0.0
    for day, etc in enumerate(data.etc_mm):
        depletion = max(0.0, depletion + etc - _effective_rain(data, day))
        if depletion > mad:
            total += depletion
            depletion = 0.0
    return total


def optimize_irrigation(data: OptimizerInput) -> IrrigationPlan:
    """Return the least-water schedule that never exceeds MAD."""
    _validate(data)
    awc = data.awc_mm
    mad = awc * data.mad_fraction
    horizon = len(data.etc_mm)
    states = int(awc // STATE_STEP_MM) + 1

    def to_index(depletion: float) -> int:
        # Floor, never round up: a state may under-represent moisture but can
        # never claim more than the soil actually holds.
        return max(0, min(states - 1, int(depletion // STATE_STEP_MM)))

    def to_mm(index: int) -> float:
        return index * STATE_STEP_MM

    start = to_index(min(data.initial_depletion_mm, awc))
    # cost[state] = (water, peak depletion); parent[day][state] = (previous state, irrigation)
    infinity = (float("inf"), float("inf"))
    cost: list[tuple[float, float]] = [infinity] * states
    cost[start] = (0.0, to_mm(start))
    parents: list[dict[int, tuple[int, float]]] = []

    for day, etc in enumerate(data.etc_mm):
        rain = _effective_rain(data, day)
        next_cost: list[tuple[float, float]] = [infinity] * states
        parent: dict[int, tuple[int, float]] = {}
        for state_index in range(states):
            if cost[state_index] == infinity:
                continue
            depletion = to_mm(state_index)
            need_to_mad = depletion + etc - rain - mad
            targets = (0.0, mad * 0.5, mad)
            amounts = {0.0}
            if need_to_mad > 0:
                amounts.add(round(need_to_mad, 6))
            for target in targets:
                amount = depletion + etc - rain - target
                if amount > 0:
                    amounts.add(round(amount, 6))
            for amount in amounts:
                after = max(0.0, min(depletion + etc - rain - amount, awc))
                if after > mad + _TOLERANCE:
                    continue
                after_index = to_index(after)
                water = cost[state_index][0] + amount
                peak = max(cost[state_index][1], after)
                candidate = (round(water, 6), round(peak, 6))
                if candidate < next_cost[after_index]:
                    next_cost[after_index] = candidate
                    parent[after_index] = (state_index, amount)
        cost = next_cost
        parents.append(parent)

    end_index = min(range(states), key=lambda index: cost[index])
    if cost[end_index] == infinity:
        raise ValueError("no feasible irrigation schedule for these inputs")

    # Reconstruct backwards.
    schedule: list[tuple[int, float]] = []
    cursor = end_index
    for day in range(horizon - 1, -1, -1):
        previous, amount = parents[day][cursor]
        schedule.append((previous, amount))
        cursor = previous
    schedule.reverse()

    days: list[IrrigationDay] = []
    depletion = to_mm(start)
    peak = depletion
    total = 0.0
    for day, (before_index, amount) in enumerate(schedule):
        before = to_mm(before_index)
        rain = _effective_rain(data, day)
        after = max(0.0, min(before + data.etc_mm[day] - rain - amount, awc))
        days.append(
            IrrigationDay(
                index=day,
                et_c_mm=data.etc_mm[day],
                effective_rain_mm=rain,
                irrigation_mm=amount,
                depletion_before_mm=before,
                depletion_after_mm=after,
                stress_threshold_mm=mad,
            )
        )
        total += amount
        peak = max(peak, after)
        depletion = after

    naive = _naive_water(data, mad)
    saved = max(0.0, naive - total)
    saved_fraction = saved / naive if naive > 0 else 0.0
    irrigation_days = sum(1 for day in days if day.irrigation_mm > 0)
    explanation = (
        f"Exact DP over {horizon} day(s): {irrigation_days} irrigation event(s), "
        f"{total:.1f} mm total versus {naive:.1f} mm for threshold refill "
        f"({saved_fraction * 100:.0f}% saved). Peak depletion {peak:.1f} mm "
        f"stayed at or below the {mad:.1f} mm stress threshold."
    )
    return IrrigationPlan(
        days=tuple(days),
        mad_mm=mad,
        awc_mm=awc,
        total_irrigation_mm=round(total, 6),
        naive_irrigation_mm=round(naive, 6),
        water_saved_mm=round(saved, 6),
        saved_fraction=round(saved_fraction, 4),
        peak_depletion_mm=round(peak, 6),
        litres_per_hectare=round(total * MM_TO_LITRES_PER_HECTARE, 3),
        explanation=explanation,
    )
