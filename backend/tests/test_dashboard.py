"""Dashboard honesty tests: farmer district is real, alerts are Bengali.

Both defects were found by operating the running app in a browser: the
greeting said "আপনার এলাকা" even after onboarding saved a district, and the
alert cards showed raw English inside a Bengali-first screen.
"""

import uuid

from app.core.dependencies import get_current_user
from app.main import app
from app.models.db_models import FarmerProfile, User
from app.services.agronomy_service import AgronomyService
from app.services.alert_localization import localize_alert

_LATIN = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")


def _has_latin(text: str) -> bool:
    return bool(set(text or "") & _LATIN)


def test_every_risk_recommendation_is_localized():
    """Property: whatever the risk engine emits, the farmer sees Bengali.

    Runs the real engine under contrasting weather so several branches
    (disease/pest high, drought low/high) are exercised.
    """
    scenarios = [
        {"temp": 34.0, "humidity": 95.0, "rainfall_mm": 80.0, "leaf_wetness_hours": 10.0},
        {"temp": 38.0, "humidity": 25.0, "rainfall_mm": 0.0, "leaf_wetness_hours": 1.0},
        {"temp": 28.0, "humidity": 60.0, "rainfall_mm": 2.0, "leaf_wetness_hours": 4.0},
    ]
    for conditions in scenarios:
        for risk in AgronomyService.evaluate_risk(conditions):
            recommendation = risk.get("recommendation")
            if not recommendation:
                continue
            bengali = localize_alert(recommendation)
            assert not _has_latin(bengali), f"English leaked for: {recommendation!r} -> {bengali!r}"


def test_localize_known_template_and_unknown_fallback():
    assert not _has_latin(localize_alert("Monitor; conditions mildly favorable."))
    fallback = localize_alert("Some new English sentence nobody reviewed")
    assert not _has_latin(fallback)


def test_dashboard_uses_saved_district_and_bengali_alerts(test_client, db_session, monkeypatch):
    import app.api.endpoints.dashboard as dashboard_mod

    uid = 3000 + (uuid.uuid4().int % 900000)
    db_session.add(User(id=uid, username=f"dash_{uid}", hashed_password="x", external_id=f"ext-{uid}"))
    db_session.add(FarmerProfile(user_id=uid, district="Rangpur", crops=["ধান"]))
    app.dependency_overrides[get_current_user] = lambda: User(
        id=uid, username=f"dash_{uid}", hashed_password="x", external_id=f"ext-{uid}"
    )

    async def fake_weather(lat, lon):
        return {"temp_mean": 25.0, "humidity": 70.0, "rainfall_mm": 0.0, "source": "test"}

    async def fake_water_balance(crop, lat, lon):
        return {"status": "Saturated"}

    async def fake_prices(crop, lat, lon):
        return {"current_prices": [], "simulated": True}

    async def fake_risk(crop, lat, lon):
        return {"alerts": ["Monitor; conditions mildly favorable."], "risk_level": "Low"}

    monkeypatch.setattr(dashboard_mod.weather_service, "get_weather_data", fake_weather)
    monkeypatch.setattr(dashboard_mod.weather_service, "calculate_water_balance", fake_water_balance)
    monkeypatch.setattr(dashboard_mod.market_service, "get_current_prices", fake_prices)
    monkeypatch.setattr(dashboard_mod.alert_service, "calculate_pest_risk", fake_risk)

    resp = test_client.get(
        "/api/dashboard/summary",
        params={"lat": 25.7, "lon": 89.2, "crops": "ধান"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["greeting"]["district"] == "Rangpur"
    assert body["alerts"], "expected one alert"
    assert not _has_latin(body["alerts"][0]["text_bn"])
