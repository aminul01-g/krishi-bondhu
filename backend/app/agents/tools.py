"""CrewAI tools bound to the KrishiBondhu service layer.

Before this module, every agent in ``app/agents/`` was constructed with no
``tools=`` argument, so the CrewAI personas could only reason from the LLM —
they never called a service. These tools wrap the real service functions
(the same ones the deterministic feature endpoints and the intelligence
orchestrator already use) as ``crewai_tools.BaseTool`` subclasses, so an
agent can now call ``agent -> tool -> service`` and ground its answer in
measured data instead of hallucinating it.

Provenance is preserved: tools return the service result as JSON, including
the service's own ``simulated`` / ``source`` flags where they exist. Nothing
here invents data; a tool that cannot run (e.g. yield prediction without a
bound database session) says so in its returned JSON instead of guessing.

Live path note: the streaming chat endpoint (``POST /chat/stream``) still
uses the intelligence orchestrator, not the CrewAI crew. The crew is the
legacy conversational path. Binding these tools makes the crew's agent
claims true again; it does not change which path is live.
"""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import date
from typing import Any, ClassVar, Optional

try:
    # CrewAI >= 1.x: BaseTool lives in crewai.tools (no crewai-tools needed)
    # and tool arg schemas are pydantic *v2* models (accessible via
    # .model_fields).
    from crewai.tools import BaseTool

    from pydantic import BaseModel, Field
except ImportError:  # pragma: no cover - pinned crewai 0.28.8 stack
    from crewai_tools import BaseTool

    # crewai-tools 0.1.6 expects pydantic *v1* arg schemas
    # (BaseTool.args_schema is typed as a v1 BaseModel and _generate_description
    # calls .schema()). Using the v2 BaseModel there breaks tool construction.
    from pydantic.v1 import BaseModel, Field


def _run_async(coro_factory):
    """Run an async service call from the tool's synchronous ``_run``.

    CrewAI invokes tools synchronously. If no event loop is running, use
    ``asyncio.run``; if one is already running (e.g. an async test), run the
    coroutine in a dedicated thread with its own loop instead of failing.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro_factory())

    result: dict[str, Any] = {}

    def _target() -> None:
        result["value"] = asyncio.run(coro_factory())

    thread = threading.Thread(target=_target, daemon=True)
    thread.start()
    thread.join()
    return result["value"]


def _to_json(payload: Any) -> str:
    return json.dumps(payload, default=str, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Market
# ---------------------------------------------------------------------------

class MarketPriceArgs(BaseModel):
    crop: str = Field(description="Crop name in English or Bengali, e.g. 'rice' or 'ধান'.")
    lat: Optional[float] = Field(default=None, description="Farm latitude, if known.")
    lon: Optional[float] = Field(default=None, description="Farm longitude, if known.")


class MarketPriceTool(BaseTool):
    name: str = "get_market_prices"
    description: str = (
        "Get the current wholesale price and 7-day price forecast for a crop "
        "from the DAM market feed when reachable, otherwise a calibrated "
        "seasonal simulation (flagged 'simulated'). Returns JSON with "
        "current_price, predicted_price, source and simulated."
    )
    args_schema: type[BaseModel] = MarketPriceArgs

    def _run(self, crop: str, lat: Optional[float] = None,
             lon: Optional[float] = None) -> str:
        from app.services.market_service import MarketService

        result = _run_async(
            lambda: MarketService().get_current_prices(crop, lat, lon)
        )
        return _to_json(result)


# ---------------------------------------------------------------------------
# Weather / water balance
# ---------------------------------------------------------------------------

class WeatherArgs(BaseModel):
    lat: float = Field(description="Latitude, e.g. 23.8 for Dhaka.")
    lon: float = Field(description="Longitude, e.g. 90.4 for Dhaka.")


class WeatherTool(BaseTool):
    name: str = "get_weather"
    description: str = (
        "Get current weather for a location from the NASA POWER API, falling "
        "back to Bangladesh monthly climate averages when the API is "
        "unreachable. Returns JSON with temperatures, humidity, rainfall and "
        "source."
    )
    args_schema: type[BaseModel] = WeatherArgs

    def _run(self, lat: float, lon: float) -> str:
        from app.services.weather_service import WeatherService

        result = _run_async(
            lambda: WeatherService().get_weather_data(lat, lon)
        )
        return _to_json(result)


class WaterBalanceArgs(BaseModel):
    crop: str = Field(description="Crop name in English or Bengali, e.g. 'rice'.")
    lat: float = Field(description="Farm latitude.")
    lon: float = Field(description="Farm longitude.")


class WaterBalanceTool(BaseTool):
    name: str = "calculate_water_balance"
    description: str = (
        "Calculate the soil water balance for a crop at a location using the "
        "Hargreaves-Samani ET0 equation: ETc, depletion, and an irrigation "
        "recommendation in mm. Returns JSON with et0_mm_day, status and "
        "irrigation_recommendation_mm."
    )
    args_schema: type[BaseModel] = WaterBalanceArgs

    def _run(self, crop: str, lat: float, lon: float) -> str:
        from app.services.weather_service import WeatherService

        result = _run_async(
            lambda: WeatherService().calculate_water_balance(crop, lat, lon)
        )
        return _to_json(result)


# ---------------------------------------------------------------------------
# Yield prediction (needs a database session for diary history)
# ---------------------------------------------------------------------------

class YieldPredictionArgs(BaseModel):
    crop: str = Field(description="Crop name in English or Bengali, e.g. 'rice'.")
    lat: float = Field(description="Farm latitude.")
    lon: float = Field(description="Farm longitude.")
    user_id: str = Field(
        default="anonymous",
        description="Farmer id, used only to look up past yield diary entries.",
    )


class YieldPredictionTool(BaseTool):
    name: str = "predict_yield"
    description: str = (
        "Predict the yield for the upcoming season for a crop at a location. "
        "Uses the trained Random Forest model when available, otherwise a "
        "hybrid simulation (flagged 'hybrid_simulation'). NDVI is a "
        "weather-derived estimate, flagged ndvi_estimated, not satellite "
        "data. Requires a database session bound via bind_db() first."
    )
    args_schema: type[BaseModel] = YieldPredictionArgs

    # Database session for the diary-history lookup in predict_yield.
    # Set by the caller (e.g. the API layer or a test) — the tool refuses to
    # run without one instead of inventing history.
    _db_session: ClassVar[Optional[Any]] = None

    @classmethod
    def bind_db(cls, session: Optional[Any]) -> None:
        cls._db_session = session

    def _run(self, crop: str, lat: float, lon: float,
             user_id: str = "anonymous") -> str:
        from app.services.yield_service import predict_yield

        if self._db_session is None:
            return _to_json({
                "error": "no_db_session",
                "message": "Yield prediction needs a database session. "
                           "Bind one with YieldPredictionTool.bind_db(session).",
            })
        result = _run_async(
            lambda: predict_yield(self._db_session, user_id, crop, lat, lon)
        )
        return _to_json(result)


# ---------------------------------------------------------------------------
# Crop vision (disease / soil image analysis)
# ---------------------------------------------------------------------------

class CropVisionArgs(BaseModel):
    image_path: str = Field(description="Local path to the crop or soil image.")
    task: str = Field(
        default="disease",
        description="Analysis task: 'disease' or 'soil'.",
    )


class CropVisionTool(BaseTool):
    name: str = "analyze_crop_image"
    description: str = (
        "Analyse a crop or soil image: disease detection or soil assessment "
        "via the 3-tier vision fallback (HuggingFace ViT, then Groq Vision, "
        "then an offline rule engine). When hosted models are unreachable "
        "the offline tier returns canned text, not a confirmed diagnosis."
    )
    args_schema: type[BaseModel] = CropVisionArgs

    def _run(self, image_path: str, task: str = "disease") -> str:
        from app.services.vision_service import VisionService

        return VisionService().analyze_image(image_path, task)


# ---------------------------------------------------------------------------
# Soil NPK analysis (deterministic, no LLM)
# ---------------------------------------------------------------------------

class SoilNPKArgs(BaseModel):
    nitrogen: float = Field(default=0.0, description="Soil nitrogen (kg/ha).")
    phosphorus: float = Field(default=0.0, description="Soil phosphorus (kg/ha).")
    potassium: float = Field(default=0.0, description="Soil potassium (kg/ha).")
    ph: float = Field(default=6.5, description="Soil pH.")
    organic_matter: float = Field(default=2.0, description="Organic matter (%).")
    crop: str = Field(default="ধান", description="Crop the soil is for.")


class SoilNPKTool(BaseTool):
    name: str = "analyze_soil_npk"
    description: str = (
        "Analyse soil NPK + pH deterministically: nutrient status, a 0-100 "
        "health score, and fertilizer recommendations. Rule-based, no LLM. "
        "Returns JSON with overall_health, health_score and recommendations."
    )
    args_schema: type[BaseModel] = SoilNPKArgs

    def _run(self, nitrogen: float = 0.0, phosphorus: float = 0.0,
             potassium: float = 0.0, ph: float = 6.5,
             organic_matter: float = 2.0, crop: str = "ধান") -> str:
        from app.services.soil_service import SoilService

        result = SoilService().analyze_npk({
            "nitrogen": nitrogen,
            "phosphorus": phosphorus,
            "potassium": potassium,
            "ph": ph,
            "organic_matter": organic_matter,
            "crop": crop,
        })
        return _to_json(result)


# ---------------------------------------------------------------------------
# Agronomy: growth stage from growing degree days
# ---------------------------------------------------------------------------

class GrowthStageArgs(BaseModel):
    crop_name: str = Field(description="Crop name, e.g. 'rice'.")
    planting_date: str = Field(
        default="",
        description="Planting date as ISO YYYY-MM-DD, or empty if unknown.",
    )


class GrowthStageTool(BaseTool):
    name: str = "predict_growth_stage"
    description: str = (
        "Predict the current growth stage of a crop from accumulated growing "
        "degree days vs its phenology curve. With a planting date but no "
        "temperature history, GDD is approximated at ~18/day (a fallback, "
        "stated in the result). Returns JSON with stage, cumulative_gdd and "
        "next_stage."
    )
    args_schema: type[BaseModel] = GrowthStageArgs

    def _run(self, crop_name: str, planting_date: str = "") -> str:
        from app.services.agronomy_service import AgronomyService

        planted = None
        if planting_date:
            planted = date.fromisoformat(planting_date)
        result = AgronomyService.predict_growth_stage(
            crop_name, planted, history_temps=[]
        )
        return _to_json(result)


# ---------------------------------------------------------------------------
# Finance: government subsidies
# ---------------------------------------------------------------------------

class SubsidyArgs(BaseModel):
    crop: str = Field(default="All", description="Crop name, or 'All'.")
    land_size: float = Field(default=0.0, description="Farm land size in acres.")


class SubsidyTool(BaseTool):
    name: str = "get_eligible_subsidies"
    description: str = (
        "List government subsidy schemes a farmer is eligible for, filtered "
        "by crop and land size. Returns a JSON list of matching schemes."
    )
    args_schema: type[BaseModel] = SubsidyArgs

    def _run(self, crop: str = "All", land_size: float = 0.0) -> str:
        from app.services.finance_service import FinanceService

        result = FinanceService().get_eligible_subsidies(crop, land_size)
        return _to_json(result)


# Single shared instances, attached to agents in app/agents/*.py.
market_price_tool = MarketPriceTool()
weather_tool = WeatherTool()
water_balance_tool = WaterBalanceTool()
yield_prediction_tool = YieldPredictionTool()
crop_vision_tool = CropVisionTool()
soil_npk_tool = SoilNPKTool()
growth_stage_tool = GrowthStageTool()
subsidy_tool = SubsidyTool()

ALL_TOOLS = [
    market_price_tool,
    weather_tool,
    water_balance_tool,
    yield_prediction_tool,
    crop_vision_tool,
    soil_npk_tool,
    growth_stage_tool,
    subsidy_tool,
]
