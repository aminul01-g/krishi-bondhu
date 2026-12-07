"""knowledge_spine

Adds agricultural provenance metadata to knowledge bases, a review workflow to
documents, and the farmer_feedback table. Additive only.

- knowledge_bases: crop_tags, region, season, source_authority, trust_level
- documents: review_status (default 'published' so existing corpora keep being
  retrievable), reviewed_by, reviewed_at, review_note
- farmer_feedback: farmer answer ratings with the cited sources

Revision ID: 0017_knowledge_spine
Revises: 0016_add_user_intent
Create Date: 2026-12-07

"""

from alembic import op
import sqlalchemy as sa

revision = "0017_knowledge_spine"
down_revision = "0016_add_user_intent"
branch_labels = None
depends_on = None


def _columns(table: str) -> list[str]:
    return [c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)]


def upgrade() -> None:
    kb_cols = _columns("knowledge_bases")
    if "crop_tags" not in kb_cols:
        op.add_column("knowledge_bases", sa.Column("crop_tags", sa.JSON(), nullable=True))
    if "region" not in kb_cols:
        op.add_column("knowledge_bases", sa.Column("region", sa.String(), nullable=True))
    if "season" not in kb_cols:
        op.add_column("knowledge_bases", sa.Column("season", sa.String(), nullable=True))
    if "source_authority" not in kb_cols:
        op.add_column("knowledge_bases", sa.Column("source_authority", sa.String(), nullable=True))
    if "trust_level" not in kb_cols:
        op.add_column(
            "knowledge_bases",
            sa.Column("trust_level", sa.String(), nullable=False, server_default="community"),
        )
        op.create_index("ix_knowledge_bases_trust_level", "knowledge_bases", ["trust_level"], unique=False)

    doc_cols = _columns("documents")
    if "review_status" not in doc_cols:
        op.add_column(
            "documents",
            sa.Column("review_status", sa.String(), nullable=False, server_default="published"),
        )
        op.create_index("ix_documents_review_status", "documents", ["review_status"], unique=False)
    if "reviewed_by" not in doc_cols:
        op.add_column("documents", sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True))
    if "reviewed_at" not in doc_cols:
        op.add_column("documents", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    if "review_note" not in doc_cols:
        op.add_column("documents", sa.Column("review_note", sa.Text(), nullable=True))

    tables = sa.inspect(op.get_bind()).get_table_names()
    if "farmer_feedback" not in tables:
        op.create_table(
            "farmer_feedback",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("workspace_id", sa.String(), sa.ForeignKey("workspaces.id"), nullable=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("conversation_id", sa.Integer(), nullable=True),
            sa.Column("query", sa.Text(), nullable=False),
            sa.Column("answer", sa.Text(), nullable=True),
            sa.Column("rating", sa.String(), nullable=False),
            sa.Column("reason", sa.String(), nullable=True),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("sources", sa.JSON(), nullable=True),
            sa.Column("status", sa.String(), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_farmer_feedback_workspace_id", "farmer_feedback", ["workspace_id"], unique=False)
        op.create_index("ix_farmer_feedback_user_id", "farmer_feedback", ["user_id"], unique=False)
        op.create_index("ix_farmer_feedback_rating", "farmer_feedback", ["rating"], unique=False)
        op.create_index("ix_farmer_feedback_status", "farmer_feedback", ["status"], unique=False)


def downgrade() -> None:
    tables = sa.inspect(op.get_bind()).get_table_names()
    if "farmer_feedback" in tables:
        op.drop_table("farmer_feedback")

    doc_cols = _columns("documents")
    if "review_status" in doc_cols:
        op.drop_index("ix_documents_review_status", table_name="documents")
        op.drop_column("documents", "review_status")
    for col in ("reviewed_by", "reviewed_at", "review_note"):
        if col in doc_cols:
            op.drop_column("documents", col)

    kb_cols = _columns("knowledge_bases")
    if "trust_level" in kb_cols:
        op.drop_index("ix_knowledge_bases_trust_level", table_name="knowledge_bases")
        op.drop_column("knowledge_bases", "trust_level")
    for col in ("crop_tags", "region", "season", "source_authority"):
        if col in kb_cols:
            op.drop_column("knowledge_bases", col)
