"""Agricultural AI agents: configuration bound to real providers/models/KBs/tools."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models.platform_models import Agent, KnowledgeBase, ProviderConnection
from app.rag.resolver import get_model_config

from .platform_common import resolve_workspace, serialize_agent

router = APIRouter()

# Only tools with a real executor in the playground/agent path may be bound.
ALLOWED_AGENT_TOOLS = ("kb_search", "weather", "water_balance", "market", "yield", "diary")

AGENT_TEMPLATES = [
    {
        "name": "Crop Disease Assistant",
        "description": "Explains likely crop problems from text questions and knowledge-base evidence. Image uploads use the farmer assistant's vision path; this agent never claims a confirmed diagnosis from text alone.",
        "system_prompt": "You are a careful crop-disease information assistant. State uncertainty, ask for missing details (crop stage, photos, weather), cite sources, and recommend local extension confirmation before pesticide use.",
        "tool_names": ["kb_search"],
        "language": "bn",
    },
    {
        "name": "Fertilizer Advisory Assistant",
        "description": "Soil-test-first fertilizer guidance grounded in the workspace knowledge base.",
        "system_prompt": "Advise on fertilizer only relative to soil tests and local recommendations. Distinguish general guidance from field-specific prescriptions and cite sources.",
        "tool_names": ["kb_search", "diary"],
        "language": "bn",
    },
    {
        "name": "Irrigation Planning Assistant",
        "description": "Irrigation planning using the weather/water-balance tools when GPS context is available.",
        "system_prompt": "Plan irrigation conservatively. Use tool evidence when available, state when weather data is missing or simulated, and never invent rainfall.",
        "tool_names": ["kb_search", "weather", "water_balance"],
        "language": "bn",
    },
    {
        "name": "Soil Knowledge Assistant",
        "description": "Soil texture, pH and fertility explanations from curated documents.",
        "system_prompt": "Explain soil concepts in simple language, base recommendations on soil tests, and cite sources.",
        "tool_names": ["kb_search", "diary"],
        "language": "bn",
    },
    {
        "name": "Agricultural Research Assistant",
        "description": "Document-grounded research Q&A over workspace knowledge bases.",
        "system_prompt": "Answer strictly from retrieved sources where possible, cite [n], and say when the sources do not answer the question.",
        "tool_names": ["kb_search"],
        "language": "en",
    },
    {
        "name": "Crop Selection Assistant",
        "description": "Season/district-aware crop choice discussion using market and yield tools when available.",
        "system_prompt": "Compare crops by season, water, market risk and farmer context. Label estimates as estimates.",
        "tool_names": ["kb_search", "market", "yield"],
        "language": "bn",
    },
    {
        "name": "Bengali Agricultural Learning Assistant",
        "description": "Simple Bengali explanations for learners and farmers.",
        "system_prompt": "Reply in simple Bengali. Short sentences, practical steps, cite sources, and invite follow-up questions.",
        "tool_names": ["kb_search"],
        "language": "bn",
    },
]


class AgentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    system_prompt: str | None = None
    provider_connection_id: str | None = None
    model_config_id: str | None = None
    knowledge_base_ids: list[str] | None = None
    tool_names: list[str] | None = None
    language: str = "en"
    temperature: float | None = None
    max_tokens: int | None = None
    is_enabled: bool = True


class AgentUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    provider_connection_id: str | None = None
    model_config_id: str | None = None
    knowledge_base_ids: list[str] | None = None
    tool_names: list[str] | None = None
    language: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    is_enabled: bool | None = None


async def _validate(db, workspace_id, body_model_id, kb_ids, tool_names, provider_connection_id=None):
    if tool_names:
        bad = [t for t in tool_names if t not in ALLOWED_AGENT_TOOLS]
        if bad:
            raise HTTPException(status_code=400, detail=f"Unsupported tool(s): {', '.join(bad)}. Allowed: {', '.join(ALLOWED_AGENT_TOOLS)}")
    if provider_connection_id:
        conn = (await db.execute(select(ProviderConnection).where(ProviderConnection.id == provider_connection_id, ProviderConnection.workspace_id == workspace_id))).scalars().first()
        if conn is None:
            raise HTTPException(status_code=404, detail="Provider connection not found in this workspace")
    if body_model_id:
        m = await get_model_config(db, workspace_id, body_model_id)
        if m is None:
            raise HTTPException(status_code=404, detail="Model not found in this workspace")
        if m.role not in ("chat", "vision"):
            raise HTTPException(status_code=400, detail=f"Agent model must be a chat/vision model (this one is '{m.role}')")
    for kb_id in kb_ids or []:
        kb = (await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.workspace_id == workspace_id))).scalars().first()
        if kb is None:
            raise HTTPException(status_code=404, detail="Knowledge base not found in this workspace")


async def _get_agent(db, workspace_id, agent_id):
    agent = (await db.execute(select(Agent).where(Agent.id == agent_id, Agent.workspace_id == workspace_id))).scalars().first()
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.get("/agents")
async def list_agents(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    rows = (await db.execute(select(Agent).where(Agent.workspace_id == ws.id).order_by(Agent.created_at.desc()))).scalars().all()
    return {"agents": [serialize_agent(a) for a in rows], "allowed_tools": list(ALLOWED_AGENT_TOOLS)}


@router.get("/agents/templates")
async def agent_templates():
    return {"templates": AGENT_TEMPLATES, "allowed_tools": list(ALLOWED_AGENT_TOOLS)}


@router.post("/agents/templates/seed", status_code=201)
async def seed_templates(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    created = []
    existing_names = {a.name for a in (await db.execute(select(Agent).where(Agent.workspace_id == ws.id))).scalars().all()}
    for tpl in AGENT_TEMPLATES:
        if tpl["name"] in existing_names:
            continue
        agent = Agent(
            workspace_id=ws.id, name=tpl["name"], description=tpl["description"],
            system_prompt=tpl["system_prompt"], tool_names=list(tpl["tool_names"]),
            language=tpl["language"], knowledge_base_ids=[],
        )
        db.add(agent)
        created.append(agent)
    await db.commit()
    for a in created:
        await db.refresh(a)
    return {"created": [serialize_agent(a) for a in created], "created_count": len(created)}


@router.post("/agents", status_code=201)
async def create_agent(body: AgentCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    await _validate(db, ws.id, body.model_config_id, body.knowledge_base_ids, body.tool_names, body.provider_connection_id)
    agent = Agent(
        workspace_id=ws.id, name=body.name.strip(), description=body.description,
        system_prompt=body.system_prompt, provider_connection_id=body.provider_connection_id,
        model_config_id=body.model_config_id, knowledge_base_ids=body.knowledge_base_ids or [],
        tool_names=body.tool_names or [], language=body.language, temperature=body.temperature,
        max_tokens=body.max_tokens, is_enabled=body.is_enabled,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return serialize_agent(agent)


@router.get("/agents/{agent_id}")
async def get_agent(agent_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    return serialize_agent(await _get_agent(db, ws.id, agent_id))


@router.patch("/agents/{agent_id}")
async def update_agent(agent_id: str, body: AgentUpdate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    agent = await _get_agent(db, ws.id, agent_id)
    data = body.model_dump(exclude_unset=True)
    await _validate(db, ws.id, data.get("model_config_id") or agent.model_config_id,
                    data.get("knowledge_base_ids") if "knowledge_base_ids" in data else None,
                    data.get("tool_names") if "tool_names" in data else None)
    for key, value in data.items():
        setattr(agent, key, value)
    await db.commit()
    await db.refresh(agent)
    return serialize_agent(agent)


@router.delete("/agents/{agent_id}")
async def delete_agent(agent_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    agent = await _get_agent(db, ws.id, agent_id)
    await db.delete(agent)
    await db.commit()
    return {"deleted": True}
