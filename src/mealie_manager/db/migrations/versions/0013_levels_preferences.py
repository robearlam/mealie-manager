"""Recipe levels and plan preferences (ADR-029).

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("recipe_cache", sa.Column("calorie_level", sa.String(), nullable=True))
    op.add_column("recipe_cache", sa.Column("protein_level", sa.String(), nullable=True))
    op.create_table(
        "recipe_ai_levels",
        sa.Column("mealie_id", sa.String(), nullable=False),
        sa.Column("calorie", sa.String(), nullable=True),
        sa.Column("protein", sa.String(), nullable=True),
        sa.Column("cost", sa.String(), nullable=True),
        sa.Column("source_updated", sa.String(), nullable=True),
        sa.Column("classified_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("mealie_id"),
    )
    with op.batch_alter_table("app_settings") as batch:
        batch.add_column(
            sa.Column(
                "nutrition_reread_done", sa.Boolean(), server_default=sa.false(), nullable=False
            )
        )
    op.add_column(
        "plans",
        sa.Column("preferences", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("plans", "preferences")
    with op.batch_alter_table("app_settings") as batch:
        batch.drop_column("nutrition_reread_done")
    op.drop_table("recipe_ai_levels")
    op.drop_column("recipe_cache", "protein_level")
    op.drop_column("recipe_cache", "calorie_level")
