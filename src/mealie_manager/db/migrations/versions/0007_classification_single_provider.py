"""Classification tables, one linked provider with an app-chosen model

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-01
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def _keep_only_the_linked_provider() -> None:
    """Keep the active provider's row; a lone row with none active stays; otherwise none do."""
    conn = op.get_bind()
    active = conn.execute(sa.text("SELECT active_provider FROM app_settings")).scalar()
    names = [row[0] for row in conn.execute(sa.text("SELECT provider FROM llm_providers"))]
    if active is None and len(names) == 1:
        return
    conn.execute(
        sa.text("DELETE FROM llm_providers WHERE provider IS NOT :active"), {"active": active}
    )


def upgrade() -> None:
    _keep_only_the_linked_provider()
    with op.batch_alter_table("llm_providers") as batch:
        batch.add_column(sa.Column("chosen_model", sa.String(), nullable=True))
        batch.drop_column("model")
    with op.batch_alter_table("app_settings") as batch:
        batch.drop_column("active_provider")
    op.add_column(
        "recipe_cache",
        sa.Column("tags", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
    )
    op.add_column(
        "plans",
        sa.Column("classification_failed", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "recipe_classifications",
        sa.Column("mealie_id", sa.String(), nullable=False),
        sa.Column("meal_fit", sa.JSON(), nullable=False),
        sa.Column("source_updated", sa.String(), nullable=True),
        sa.Column("classified_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("mealie_id"),
    )
    op.create_table(
        "ingredient_classifications",
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("canonical_name", sa.String(), nullable=False),
        sa.Column("perishable", sa.Boolean(), nullable=False),
        sa.Column("classified_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("ingredient_classifications")
    op.drop_table("recipe_classifications")
    with op.batch_alter_table("plans") as batch:
        batch.drop_column("classification_failed")
    with op.batch_alter_table("recipe_cache") as batch:
        batch.drop_column("tags")
    with op.batch_alter_table("app_settings") as batch:
        batch.add_column(sa.Column("active_provider", sa.String(), nullable=True))
    with op.batch_alter_table("llm_providers") as batch:
        batch.add_column(sa.Column("model", sa.String(), nullable=True))
        batch.drop_column("chosen_model")
