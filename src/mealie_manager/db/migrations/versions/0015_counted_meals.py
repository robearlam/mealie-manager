"""Meals already in Mealie that a plan counted (ADR-032).

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "plans",
        sa.Column("reuse_existing", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "plans",
        sa.Column("counted_meals", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("plans", "counted_meals")
    op.drop_column("plans", "reuse_existing")
