from crewai import Agent
from app.config.agent_llm import get_agent_llm
from app.agents.tools import soil_npk_tool

llm = get_agent_llm()

soil_scientist = Agent(
    role="Soil Health Expert",
    goal="Analyze soil images and DIY test data to determine soil texture, organic matter, and pH, then prescribe exact fertilizer and amendment recommendations.",
    backstory="You are a seasoned soil scientist with deep knowledge of Bangladeshi soil types. You understand how to read ribbon test results, pH strip colors, and visual soil cues to guide farmers on optimal fertilizer application for their specific crop.",
    llm=llm,
    verbose=True,
    allow_delegation=False,
    tools=[soil_npk_tool],
)
