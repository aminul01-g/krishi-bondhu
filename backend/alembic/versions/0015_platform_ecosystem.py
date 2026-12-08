"""platform_ecosystem

Adds the multi-provider AI/RAG platform tables (workspaces, provider
connections, model configurations, knowledge bases, documents, ingestion
jobs, chunks, RAG configurations, playground conversations/messages, traces,
audit logs, agents, evaluations, workflows). Additive only — no existing
tables are altered.

Tables are created from the SQLAlchemy metadata for the platform models so
the migration cannot drift from ``app/models/platform_models.py``.
On PostgreSQL a pgvector mirror column (``embedding_vector vector(3072)``,
zero-padded) is added to document_chunks; canonical embeddings remain in
the portable ``embedding_json`` column.

Revision ID: 0015_platform_ecosystem
Revises: 0014_add_missing_tables
Create Date: 2026-12-07

"""

from alembic import op

revision = "0015_platform_ecosystem"
down_revision = "0014_add_missing_tables"
branch_labels = None
depends_on = None

PLATFORM_TABLES = [
    "workspaces",
    "workspace_members",
    "provider_connections",
    "model_configurations",
    "knowledge_bases",
    "documents",
    "document_versions",
    "ingestion_jobs",
    "document_chunks",
    "rag_configurations",
    "playground_conversations",
    "playground_messages",
    "ai_traces",
    "audit_logs",
    "agents",
    "evaluation_datasets",
    "evaluation_items",
    "evaluation_runs",
    "workflows",
    "workflow_executions",
]


def upgrade() -> None:
    import app.models  # noqa: F401  (registers all models on the metadata)
    from app.models.db_models import Base

    tables = [Base.metadata.tables[name] for name in PLATFORM_TABLES if name in Base.metadata.tables]
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, tables=tables, checkfirst=True)

    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS embedding_vector vector(3072)")
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_vector "
            "ON document_chunks USING hnsw (embedding_vector vector_cosine_ops)"
        )


def downgrade() -> None:
    import app.models  # noqa: F401
    from app.models.db_models import Base

    tables = [Base.metadata.tables[name] for name in reversed(PLATFORM_TABLES) if name in Base.metadata.tables]
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS embedding_vector")
    Base.metadata.drop_all(bind=bind, tables=tables, checkfirst=True)
