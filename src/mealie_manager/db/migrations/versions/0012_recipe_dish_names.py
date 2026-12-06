"""Store the AI's dish name for each library recipe (ADR-020).

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recipe_dish_names",
        sa.Column("mealie_id", sa.String(), nullable=False),
        sa.Column("dish_name", sa.String(), nullable=False),
        sa.Column("source_updated", sa.String(), nullable=True),
        sa.Column("classified_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("mealie_id"),
    )


def downgrade() -> None:
    op.drop_table("recipe_dish_names")
