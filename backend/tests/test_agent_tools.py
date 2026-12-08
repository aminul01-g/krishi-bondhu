"""Tests for the CrewAI agent -> tool -> service wiring.

Before the tool binding (branch p1/krishi-bondhu-agent-tools), every agent
in ``app/agents/`` was constructed with no ``tools=`` argument, so the
CrewAI personas could only reason from the LLM and never called a service.
These tests pin the wiring:

- each of the 8 domain agents has exactly the tool that matches its role;
- calling a tool actually invokes the underlying service function;
- the end-to-end paths work offline (simulated market data, climate-average
  weather fallback, hybrid-simulation yield fallback);
- the yield tool refuses to run without a bound database session instead
  of inventing diary history.

No test here calls an LLM and no test hits the network.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Agent -> tool binding
# ---------------------------------------------------------------------------

AGENT_TOOL = {
    "app.agents.market_advisor": ("market_advisor", "get_market_prices"),
    "app.agents.weather_advisor": ("weather_advisor", "get_weather"),
    "app.agents.water_advisor": ("water_advisor", "calculate_water_balance"),
    "app.agents.yield_planner": ("yield_planner", "predict_yield"),
    "app.agents.disease_analyst": ("disease_analyst", "analyze_crop_image"),
    "app.agents.soil_scientist": ("soil_scientist", "analyze_soil_npk"),
    "app.agents.agronomist_expert": ("agronomist_expert", "predict_growth_stage"),
    "app.agents.finance_advisor": ("finance_advisor", "get_eligible_subsidies"),
}


@pytest.mark.parametrize(
    "module,expected", list(AGENT_TOOL.items()), ids=list(AGENT_TOOL.keys())
)
def test_agent_has_its_tool_bound(module, expected):
    """Each domain agent exposes exactly one tool, the one matching its role."""
    agent_name, tool_name = expected
    import importlib

    agent = getattr(importlib.import_module(module), agent_name)
    assert len(agent.tools) == 1, f"{agent_name} should have exactly 1 tool"
    tool = agent.tools[0]
    assert tool.name == tool_name
    assert tool.description, f"{tool_name} must have a description"


def test_all_tools_have_name_and_description():
    """Every tool in the registry is usable by an LLM: named and described."""
    from app.agents.tools import ALL_TOOLS

    assert len(ALL_TOOLS) == 8
    names = [t.name for t in ALL_TOOLS]
    assert len(set(names)) == len(names), "tool names must be unique"
    for tool in ALL_TOOLS:
        assert tool.name and tool.description


def test_crew_agents_carry_tools():
    """The default KrishiCrew includes the tooled agents with tools attached."""
    from app.crews.krishi_crew import KrishiCrew

    crew = KrishiCrew().create_crew()
    by_role = {a.role: a for a in crew.agents}
    assert len(by_role["Market Intelligence Advisor"].tools) == 1
    assert len(by_role["Weather Advisor Agent"].tools) == 1


# ---------------------------------------------------------------------------
# Tool -> service wiring (mocked service, assert it is called)
# ---------------------------------------------------------------------------

def test_market_tool_calls_service():
    from app.agents.tools import market_price_tool

    payload = {"crop": "rice", "current_price": 55.0, "simulated": True}
    with patch(
        "app.services.market_service.MarketService.get_current_prices",
        new=AsyncMock(return_value=payload),
    ) as mocked, patch("app.services.market_service.Redis") as mock_redis_cls:
        mock_redis_cls.from_url.return_value.ping.return_value = True
        result = json.loads(market_price_tool._run(crop="rice", lat=23.8, lon=90.4))
    mocked.assert_awaited_once_with("rice", 23.8, 90.4)
    assert result["current_price"] == 55.0
    assert result["simulated"] is True


def test_weather_tool_calls_service():
    from app.agents.tools import weather_tool

    payload = {"temp_mean": 28.5, "source": "climate_average"}
    with patch(
        "app.services.weather_service.WeatherService.get_weather_data",
        new=AsyncMock(return_value=payload),
    ) as mocked:
        result = json.loads(weather_tool._run(lat=23.8, lon=90.4))
    mocked.assert_awaited_once_with(23.8, 90.4)
    assert result["source"] == "climate_average"


def test_water_balance_tool_calls_service():
    from app.agents.tools import water_balance_tool

    payload = {"et0_mm_day": 5.1, "status": "irrigate"}
    with patch(
        "app.services.weather_service.WeatherService.calculate_water_balance",
        new=AsyncMock(return_value=payload),
    ) as mocked:
        result = json.loads(water_balance_tool._run(crop="rice", lat=23.8, lon=90.4))
    mocked.assert_awaited_once_with("rice", 23.8, 90.4)
    assert result["et0_mm_day"] == 5.1


def test_vision_tool_calls_service():
    from app.agents.tools import crop_vision_tool

    with patch(
        "app.services.vision_service.VisionService.analyze_image",
        return_value="Offline: leaf looks healthy",
    ) as mocked:
        result = crop_vision_tool._run(image_path="/tmp/leaf.jpg", task="disease")
    mocked.assert_called_once_with("/tmp/leaf.jpg", "disease")
    assert "healthy" in result


def test_soil_tool_calls_service():
    from app.agents.tools import soil_npk_tool

    payload = {"overall_health": "ভালো", "health_score": 90}
    with patch(
        "app.services.soil_service.SoilService.analyze_npk",
        return_value=payload,
    ) as mocked:
        result = json.loads(soil_npk_tool._run(
            nitrogen=40, phosphorus=30, potassium=35, ph=6.5,
            organic_matter=2.5, crop="rice",
        ))
    mocked.assert_called_once()
    assert result["health_score"] == 90


def test_growth_stage_tool_calls_service():
    from app.agents.tools import growth_stage_tool

    payload = {"crop": "rice", "stage": "Tillering", "cumulative_gdd": 450.0}
    with patch(
        "app.services.agronomy_service.AgronomyService.predict_growth_stage",
        return_value=payload,
    ) as mocked:
        result = json.loads(growth_stage_tool._run(
            crop_name="rice", planting_date="2026-01-15"
        ))
    mocked.assert_called_once()
    assert result["stage"] == "Tillering"


def test_subsidy_tool_calls_service():
    from app.agents.tools import subsidy_tool

    payload = [{"scheme": "Test Subsidy"}]
    with patch(
        "app.services.finance_service.FinanceService.get_eligible_subsidies",
        return_value=payload,
    ) as mocked:
        result = json.loads(subsidy_tool._run(crop="rice", land_size=2.0))
    mocked.assert_called_once_with("rice", 2.0)
    assert result[0]["scheme"] == "Test Subsidy"


# ---------------------------------------------------------------------------
# Yield tool: database session handling
# ---------------------------------------------------------------------------

def test_yield_tool_refuses_without_db():
    """Without a bound session the tool says so instead of inventing history."""
    from app.agents.tools import YieldPredictionTool, yield_prediction_tool

    YieldPredictionTool.bind_db(None)
    result = json.loads(yield_prediction_tool._run(
        crop="rice", lat=23.8, lon=90.4
    ))
    assert result["error"] == "no_db_session"


@pytest.mark.asyncio
async def test_yield_tool_calls_service_with_db(db_session):
    from app.agents.tools import YieldPredictionTool, yield_prediction_tool

    payload = {"predicted_yield": 4.2, "prediction_source": "hybrid_simulation"}
    YieldPredictionTool.bind_db(db_session)
    try:
        with patch(
            "app.services.yield_service.predict_yield",
            new=AsyncMock(return_value=payload),
        ) as mocked:
            result = json.loads(yield_prediction_tool._run(
                crop="rice", lat=23.8, lon=90.4, user_id="test_user"
            ))
        mocked.assert_awaited_once_with(db_session, "test_user", "rice", 23.8, 90.4)
        assert result["predicted_yield"] == 4.2
    finally:
        YieldPredictionTool.bind_db(None)


# ---------------------------------------------------------------------------
# End-to-end, offline (no mocks on the service itself, only on the network)
# ---------------------------------------------------------------------------

def test_market_tool_end_to_end_simulated():
    """Agent -> tool -> service -> simulated market data, no network."""
    from app.agents.tools import market_price_tool

    with patch("app.services.market_service.Redis") as mock_redis_cls:
        mock_redis = MagicMock()
        mock_redis.get.return_value = None
        mock_redis_cls.from_url.return_value = mock_redis
        result = json.loads(market_price_tool._run(crop="rice"))
    assert result["crop"] == "rice"
    assert result["simulated"] is True
    assert result["current_price"] > 0
    assert result["predicted_price"] > 0


@pytest.mark.asyncio
async def test_weather_tool_end_to_end_climate_fallback():
    """Agent -> tool -> service -> climate averages when NASA POWER fails."""
    from app.agents.tools import weather_tool

    with patch("app.services.weather_service.httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__ = MagicMock(
            side_effect=Exception("Network error")
        )
        mock_client.return_value.__aexit__ = MagicMock(return_value=False)
        result = json.loads(weather_tool._run(lat=23.8, lon=90.4))
    assert "temp_max" in result
    assert result["source"] in ["climate_average", "nasa_power"]


def test_soil_tool_end_to_end_deterministic():
    """Agent -> tool -> deterministic NPK analysis, no network, no mocks."""
    from app.agents.tools import soil_npk_tool

    result = json.loads(soil_npk_tool._run(
        nitrogen=40, phosphorus=30, potassium=35, ph=6.5,
        organic_matter=2.5, crop="rice",
    ))
    assert "health_score" in result
    assert 0 <= result["health_score"] <= 100
    assert result["recommendations"]


@pytest.mark.asyncio
async def test_yield_tool_end_to_end_hybrid_simulation(db_session):
    """Agent -> tool -> real predict_yield with no model file: hybrid sim."""
    from app.agents.tools import YieldPredictionTool, yield_prediction_tool

    YieldPredictionTool.bind_db(db_session)
    try:
        with patch(
            "app.services.yield_service._load_yield_model", return_value=None
        ), patch(
            "app.services.yield_service.get_satellite_ndvi",
            new=AsyncMock(return_value=0.5),
        ), patch(
            "app.services.yield_service._get_weather_features",
            new=AsyncMock(return_value={
                "rainfall_mm": 800.0, "temp_mean": 28.0, "humidity": 75.0,
            }),
        ):
            result = json.loads(yield_prediction_tool._run(
                crop="rice", lat=23.8, lon=90.4, user_id="test_user"
            ))
    finally:
        YieldPredictionTool.bind_db(None)
    assert "predicted_yield" in result
    assert result["predicted_yield"] > 0
    assert result["prediction_source"] == "hybrid_simulation"
