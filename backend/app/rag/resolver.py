"""Resolve stored provider/model configurations to live adapters.

A ModelConfiguration resolves through its ProviderConnection (decrypting the
API key in memory only). Configurations without a connection resolve by their
``provider_type`` (``local`` sentence-transformers, ``mock`` for tests/demo).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_secret
from app.models.platform_models import ModelConfiguration, ProviderConnection
from app.providers import ProviderError, get_adapter


async def get_model_config(db: AsyncSession, workspace_id: str, model_config_id: str | None) -> ModelConfiguration | None:
    if not model_config_id:
        return None
    from sqlalchemy import select

    row = (
        await db.execute(
            select(ModelConfiguration).where(
                ModelConfiguration.id == model_config_id,
                ModelConfiguration.workspace_id == workspace_id,
            )
        )
    ).scalars().first()
    return row


async def resolve_adapter(db: AsyncSession, workspace_id: str, model_config: ModelConfiguration):
    """Return (adapter, model_id_str) for a stored model configuration."""
    if model_config.provider_connection_id:
        from sqlalchemy import select

        conn = (
            await db.execute(
                select(ProviderConnection).where(
                    ProviderConnection.id == model_config.provider_connection_id,
                    ProviderConnection.workspace_id == workspace_id,
                )
            )
        ).scalars().first()
        if conn is None:
            raise ProviderError("The provider connection for this model no longer exists")
        if not conn.is_enabled:
            raise ProviderError(f"Provider connection '{conn.name}' is disabled")
        api_key = decrypt_secret(conn.encrypted_api_key)
        adapter = get_adapter(conn.provider_type, api_key=api_key, base_url=conn.base_url)
        return adapter, model_config.model_id
    ptype = (model_config.provider_type or "local").lower()
    return get_adapter(ptype), model_config.model_id


async def default_model(db: AsyncSession, workspace_id: str, role: str) -> ModelConfiguration | None:
    from sqlalchemy import select

    stmt = (
        select(ModelConfiguration)
        .where(
            ModelConfiguration.workspace_id == workspace_id,
            ModelConfiguration.role == role,
            ModelConfiguration.is_enabled.is_(True),
        )
        .order_by(ModelConfiguration.is_default.desc(), ModelConfiguration.created_at.asc())
    )
    return (await db.execute(stmt)).scalars().first()


def estimated_cost(model_config: ModelConfiguration | None, token_usage: dict | None) -> float | None:
    """Cost estimate ONLY when the user supplied pricing on the model config.
    Returns None (displayed as unknown) otherwise — prices are never guessed."""
    if model_config is None or not token_usage:
        return None
    in_price = getattr(model_config, "input_price_per_1m", None)
    out_price = getattr(model_config, "output_price_per_1m", None)
    if in_price is None and out_price is None:
        return None
    total = 0.0
    if in_price is not None and isinstance(token_usage.get("prompt_tokens"), (int, float)):
        total += (token_usage["prompt_tokens"] / 1_000_000) * float(in_price)
    if out_price is not None and isinstance(token_usage.get("completion_tokens"), (int, float)):
        total += (token_usage["completion_tokens"] / 1_000_000) * float(out_price)
    return round(total, 8)
