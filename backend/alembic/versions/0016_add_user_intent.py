"""add_user_intent

Adds `users.intent` (farmer|builder|organization, nullable) used for the
onboarding intent fork. Nullable: existing users have intent NULL until they
choose (the frontend routes null-intent users to the fork once).

Revision ID: 0016_add_user_intent
Revises: 0015_platform_ecosystem
Create Date: 2026-12-07

"""

from alembic import op
import sqlalchemy as sa

revision = "0016_add_user_intent"
down_revision = "0015_platform_ecosystem"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c["name"] for c in inspector.get_columns("users")]
    if "intent" not in columns:
        op.add_column("users", sa.Column("intent", sa.String(), nullable=True))
        op.create_index("ix_users_intent", "users", ["intent"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c["name"] for c in inspector.get_columns("users")]
    if "intent" in columns:
        op.drop_index("ix_users_intent", table_name="users")
        op.drop_column("users", "intent")
