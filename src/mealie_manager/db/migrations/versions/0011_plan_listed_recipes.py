"""Record the recipes that reached each plan's shopping list (ADR-018).

Existing plans with a list are backfilled from their saved recipe slots, so a later save does
not add those recipes a second time.

Revision ID: 0011
Revises: 0010
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "plans",
        sa.Column("listed_recipe_ids", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
    )
    _backfill()


def _backfill() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT plan_slots.plan_id, plan_slots.mealie_recipe_id FROM plan_slots"
            " JOIN plans ON plans.id = plan_slots.plan_id"
            " WHERE plans.mealie_list_id IS NOT NULL AND plan_slots.kind = 'recipe'"
            " AND plan_slots.save_status = 'saved' AND plan_slots.mealie_recipe_id IS NOT NULL"
            " ORDER BY plan_slots.plan_id, plan_slots.date, plan_slots.id"
        )
    ).all()
    listed: dict[int, dict[str, None]] = {}
    for plan_id, recipe_id in rows:
        listed.setdefault(plan_id, {})[recipe_id] = None
    statement = sa.text("UPDATE plans SET listed_recipe_ids = :ids WHERE id = :id")
    for plan_id, recipe_ids in listed.items():
        bind.execute(statement, {"ids": json.dumps(list(recipe_ids)), "id": plan_id})


def downgrade() -> None:
    with op.batch_alter_table("plans") as batch_op:
        batch_op.drop_column("listed_recipe_ids")
