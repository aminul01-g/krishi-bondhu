"""Provider connections, credential rotation, model configurations, discovery."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_secret, mask_secret
from app.core.rate_limit import limiter
from app.core.platform_deps import write_audit
from app.db import get_db
from app.models.db_models import User
from app.models.platform_models import ModelConfiguration, ProviderConnection
from app.providers import PROVIDER_PRESETS, ProviderError, list_presets
from app.providers.factory import get_adapter as factory_get_adapter

from .platform_common import resolve_workspace, serialize_model, serialize_provider

router = APIRouter()

MODEL_ROLES = ("chat", "embedding", "rerank", "vision", "audio")


class ProviderCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    provider_type: str
    base_url: str | None = None
    api_key: str | None = None
    is_enabled: bool = True
    is_default: bool = False


class ProviderUpdate(BaseModel):
    name: str | None = None
    base_url: str | None = None
    api_key: str | None = None  # when provided (non-empty), rotates the stored credential
    is_enabled: bool | None = None
    is_default: bool | None = None


class ModelCreate(BaseModel):
    provider_connection_id: str | None = None
    provider_type: str | None = None  # for connection-less models: local|mock
    model_id: str = Field(..., min_length=1)
    display_name: str | None = None
    role: str = "chat"
    capabilities: list[str] | None = None
    context_limit: int | None = None
    max_output_tokens: int | None = None
    temperature: float | None = None
    embedding_dim: int | None = None
    input_price_per_1m: float | None = None
    output_price_per_1m: float | None = None
    is_default: bool = False
    is_enabled: bool = True


class ModelUpdate(BaseModel):
    display_name: str | None = None
    model_id: str | None = None
    role: str | None = None
    capabilities: list[str] | None = None
    context_limit: int | None = None
    max_output_tokens: int | None = None
    temperature: float | None = None
    embedding_dim: int | None = None
    input_price_per_1m: float | None = None
    output_price_per_1m: float | None = None
    is_default: bool | None = None
    is_enabled: bool | None = None


def _clean_base_url(value: str | None) -> str | None:
    """Strip copy-paste whitespace and require a valid http(s) URL."""
    from urllib.parse import urlparse

    cleaned = (value or "").strip().rstrip("/")
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=400, detail="base_url must be a valid http(s) URL (e.g. https://api.groq.com/openai/v1)")
    return cleaned


def _validate_preset(provider_type: str, base_url: str | None, api_key: str | None) -> dict:
    preset = PROVIDER_PRESETS.get((provider_type or "").lower())
    if preset is None:
        raise HTTPException(status_code=400, detail=f"Unknown provider_type '{provider_type}'. Supported: {', '.join(sorted(PROVIDER_PRESETS))}")
    if preset.get("requires_base_url") and not base_url:
        raise HTTPException(status_code=400, detail=f"A base_url is required for provider type '{provider_type}'")
    if preset.get("requires_key") and not api_key:
        # Allow creating a disabled connection without a key; enabling requires one later.
        pass
    return preset


async def _adapter_for_conn(db, conn: ProviderConnection):
    from app.core.crypto import decrypt_secret

    return factory_get_adapter(conn.provider_type, api_key=decrypt_secret(conn.encrypted_api_key), base_url=conn.base_url)


async def _get_conn(db, workspace_id, conn_id) -> ProviderConnection:
    conn = (await db.execute(select(ProviderConnection).where(ProviderConnection.id == conn_id, ProviderConnection.workspace_id == workspace_id))).scalars().first()
    if conn is None:
        raise HTTPException(status_code=404, detail="Provider connection not found")
    return conn


async def _get_model(db, workspace_id, model_id) -> ModelConfiguration:
    m = (await db.execute(select(ModelConfiguration).where(ModelConfiguration.id == model_id, ModelConfiguration.workspace_id == workspace_id))).scalars().first()
    if m is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return m


async def _clear_default(db, workspace_id, role, except_id=None):
    stmt = update(ModelConfiguration).where(
        ModelConfiguration.workspace_id == workspace_id,
        ModelConfiguration.role == role,
        ModelConfiguration.is_default.is_(True),
    )
    if except_id:
        stmt = stmt.where(ModelConfiguration.id != except_id)
    await db.execute(stmt)


@router.get("/presets")
async def presets():
    return {"presets": list_presets()}


# --- Provider connections ----------------------------------------------------

@router.get("/providers")
async def list_providers(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    rows = (await db.execute(select(ProviderConnection).where(ProviderConnection.workspace_id == ws.id).order_by(ProviderConnection.created_at.asc()))).scalars().all()
    return {"providers": [serialize_provider(c) for c in rows]}


@router.post("/providers", status_code=201)
async def create_provider(body: ProviderCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    _validate_preset(body.provider_type, body.base_url, body.api_key)
    cleaned_base_url = _clean_base_url(body.base_url) or _clean_base_url(PROVIDER_PRESETS[body.provider_type.lower()].get("base_url"))
    cleaned_api_key = body.api_key.strip() if isinstance(body.api_key, str) else body.api_key
    if body.is_default:
        await db.execute(
            update(ProviderConnection).where(ProviderConnection.workspace_id == ws.id, ProviderConnection.is_default.is_(True)).values(is_default=False)
        )
    conn = ProviderConnection(
        workspace_id=ws.id,
        name=body.name.strip(),
        provider_type=body.provider_type.lower(),
        base_url=cleaned_base_url,
        encrypted_api_key=encrypt_secret(cleaned_api_key) if cleaned_api_key else None,
        api_key_hint=mask_secret(cleaned_api_key) if cleaned_api_key else None,
        is_enabled=body.is_enabled,
        is_default=body.is_default,
        last_test_status="untested",
    )
    db.add(conn)
    await write_audit(db, workspace_id=ws.id, actor_user_id=user.id, action="provider.create", resource_type="provider", resource_id=conn.id,
                      detail={"provider_type": conn.provider_type, "has_api_key": bool(body.api_key)})
    await db.commit()
    await db.refresh(conn)
    return serialize_provider(conn)


@router.get("/providers/{provider_id}")
async def get_provider(provider_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    return serialize_provider(await _get_conn(db, ws.id, provider_id))


@router.patch("/providers/{provider_id}")
async def update_provider(provider_id: str, body: ProviderUpdate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, user = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    conn = await _get_conn(db, ws.id, provider_id)
    if body.name is not None:
        conn.name = body.name.strip() or conn.name
    if body.base_url is not None:
        _validate_preset(conn.provider_type, body.base_url or conn.base_url, None)
        conn.base_url = _clean_base_url(body.base_url)
    if body.api_key:
        rotated_key = body.api_key.strip()
        conn.encrypted_api_key = encrypt_secret(rotated_key)
        conn.api_key_hint = mask_secret(rotated_key)
        conn.last_test_status = "untested"
        conn.last_test_message = None
        await write_audit(db, workspace_id=ws.id, actor_user_id=user.id, action="provider.credential.rotate", resource_type="provider", resource_id=conn.id)
    if body.is_enabled is not None:
        conn.is_enabled = body.is_enabled
    if body.is_default is not None:
        if body.is_default:
            await db.execute(update(ProviderConnection).where(ProviderConnection.workspace_id == ws.id, ProviderConnection.id != conn.id, ProviderConnection.is_default.is_(True)).values(is_default=False))
        conn.is_default = body.is_default
    await db.commit()
    await db.refresh(conn)
    return serialize_provider(conn)


@router.delete("/providers/{provider_id}")
async def delete_provider(provider_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    conn = await _get_conn(db, ws.id, provider_id)
    models = (await db.execute(select(ModelConfiguration).where(ModelConfiguration.provider_connection_id == conn.id))).scalars().all()
    if models:
        raise HTTPException(status_code=409, detail=f"Provider has {len(models)} model(s); delete or reassign them first")
    await db.delete(conn)
    await db.commit()
    return {"deleted": True}


@router.post("/providers/{provider_id}/test-connection")
@limiter.limit("10/minute")
async def test_connection(request: Request, provider_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    conn = await _get_conn(db, ws.id, provider_id)
    detail = ""
    ok = False
    try:
        adapter = await _adapter_for_conn(db, conn)
        if getattr(adapter, "supports_model_discovery", False):
            models = await adapter.list_models()
            ok = True
            detail = f"Connected; {len(models)} model(s) discovered"
        elif conn.provider_type == "mock":
            ok = True
            detail = "Mock provider reachable (deterministic test adapter)"
        elif conn.provider_type == "local":
            ok = True
            detail = "Local adapter available (sentence-transformers loads on first embedding)"
        else:
            # No discovery endpoint: do not fake verification.
            ok = True
            detail = "Connection configuration accepted. This provider has no model-discovery endpoint, so connectivity was not fully verified — run a chat/embedding call to confirm."
    except ProviderError as exc:
        ok = False
        detail = exc.message
    except Exception as exc:  # pragma: no cover
        ok = False
        detail = f"{exc.__class__.__name__}: {exc}"[:500]
    conn.last_test_status = "ok" if ok else "failed"
    conn.last_test_message = detail[:1000]
    conn.last_test_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(conn)
    return {"ok": ok, "detail": detail, "provider": serialize_provider(conn)}


@router.post("/providers/{provider_id}/discover-models")
async def discover_models(provider_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    conn = await _get_conn(db, ws.id, provider_id)
    adapter = await _adapter_for_conn(db, conn)
    if not getattr(adapter, "supports_model_discovery", False):
        raise HTTPException(status_code=400, detail="This provider does not support model discovery; add models manually by identifier")
    try:
        models = await adapter.list_models()
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from None
    return {"models": [{"model_id": m.model_id, "display_name": m.display_name, "capabilities": m.capabilities} for m in models]}


# --- Model configurations ------------------------------------------------------

@router.get("/models")
async def list_models(ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db),
                      role: str | None = Query(default=None), provider_connection_id: str | None = Query(default=None)):
    ws, _, _ = ws_role
    stmt = select(ModelConfiguration).where(ModelConfiguration.workspace_id == ws.id)
    if role:
        stmt = stmt.where(ModelConfiguration.role == role)
    if provider_connection_id:
        stmt = stmt.where(ModelConfiguration.provider_connection_id == provider_connection_id)
    rows = (await db.execute(stmt.order_by(ModelConfiguration.created_at.asc()))).scalars().all()
    return {"models": [serialize_model(m) for m in rows]}


def _validate_model_capability(role: str, provider_type: str | None, conn_type: str | None) -> None:
    effective = (conn_type or provider_type or "").lower()
    if role == "embedding" and effective == "anthropic":
        raise HTTPException(status_code=400, detail="Anthropic does not offer an embeddings API; choose an embedding-capable provider/model for the embedding role")
    if role == "vision" and effective in ("anthropic",):
        # Anthropic vision exists but our adapter passes text only; be explicit.
        raise HTTPException(status_code=400, detail="Vision models are not wired through the Anthropic adapter; use a vision-capable OpenAI-compatible/Gemini model")


@router.post("/models", status_code=201)
async def create_model(body: ModelCreate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    if body.role not in MODEL_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Supported: {', '.join(MODEL_ROLES)}")
    conn = None
    provider_type = body.provider_type.lower() if body.provider_type else None
    if body.provider_connection_id:
        conn = await _get_conn(db, ws.id, body.provider_connection_id)
        provider_type = conn.provider_type
    elif provider_type is None:
        provider_type = "local"
    _validate_model_capability(body.role, provider_type, conn.provider_type if conn else None)
    # Build an adapter solely to sanity-check capability flags when a connection exists.
    capabilities = list(body.capabilities or [])
    if body.role == "embedding" and "embedding" not in capabilities:
        capabilities.append("embedding")
    if body.role == "chat" and "chat" not in capabilities:
        capabilities.append("chat")
    if body.role == "vision" and "vision" not in capabilities:
        capabilities.append("vision")
    if body.is_default:
        await _clear_default(db, ws.id, body.role)
    m = ModelConfiguration(
        workspace_id=ws.id,
        provider_connection_id=conn.id if conn else None,
        provider_type=provider_type,
        display_name=(body.display_name or body.model_id).strip(),
        model_id=body.model_id.strip(),
        role=body.role,
        capabilities=capabilities,
        context_limit=body.context_limit,
        max_output_tokens=body.max_output_tokens,
        temperature=body.temperature,
        embedding_dim=body.embedding_dim,
        input_price_per_1m=body.input_price_per_1m,
        output_price_per_1m=body.output_price_per_1m,
        is_default=body.is_default,
        is_enabled=body.is_enabled,
    )
    db.add(m)
    await write_audit(db, workspace_id=ws.id, actor_user_id=user_id_of(ws_role), action="model.create", resource_type="model", resource_id=m.id, detail={"role": m.role})
    await db.commit()
    await db.refresh(m)
    return serialize_model(m)


def user_id_of(ws_role) -> int | None:
    try:
        return ws_role[2].id
    except Exception:
        return None


@router.get("/models/{model_id}")
async def get_model(model_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, _, _ = ws_role
    return serialize_model(await _get_model(db, ws.id, model_id))


@router.patch("/models/{model_id}")
async def update_model(model_id: str, body: ModelUpdate, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    m = await _get_model(db, ws.id, model_id)
    data = body.model_dump(exclude_unset=True)
    if "role" in data and data["role"] is not None and data["role"] not in MODEL_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Supported: {', '.join(MODEL_ROLES)}")
    if data.get("is_default"):
        await _clear_default(db, ws.id, m.role, except_id=m.id)
    for key, value in data.items():
        if value is not None:
            setattr(m, key, value)
    await db.commit()
    await db.refresh(m)
    return serialize_model(m)


@router.delete("/models/{model_id}")
async def delete_model(model_id: str, ws_role=Depends(resolve_workspace), db: AsyncSession = Depends(get_db)):
    ws, role, _ = ws_role
    if role == "viewer":
        raise HTTPException(status_code=404, detail="Workspace not found")
    m = await _get_model(db, ws.id, model_id)
    await db.delete(m)
    await db.commit()
    return {"deleted": True}
