"""initial schema: app_settings, plans, plan_slots, recipe_cache

Revision ID: 0001
Revises:
Create Date: 2026-11-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

DEFAULT_STAPLES = '["salt","pepper","black pepper","olive oil","vegetable oil","water"]'


def upgrade() -> None:
    app_settings = op.create_table(
        "app_settings",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("admin_password_hash", sa.String(), nullable=True),
        sa.Column("password_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("mealie_base_url", sa.String(), nullable=True),
        sa.Column("mealie_api_key_enc", sa.String(), nullable=True),
        sa.Column("active_provider", sa.String(), nullable=True),
        sa.Column("no_repeat_days", sa.Integer(), server_default="14", nullable=False),
        sa.Column("suggestion_count", sa.Integer(), server_default="3", nullable=False),
        sa.Column(
            "staples", sa.JSON(), server_default=sa.text(f"'{DEFAULT_STAPLES}'"), nullable=False
        ),
        sa.CheckConstraint("id = 1", name="ck_app_settings_single_row"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.bulk_insert(app_settings, [{"id": 1}])

    op.create_table(
        "plans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("people", sa.Integer(), nullable=False),
        sa.Column("meals", sa.JSON(), nullable=False),
        sa.Column("leftovers", sa.String(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), server_default="draft", nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "plan_slots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("meal", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("mealie_recipe_id", sa.String(), nullable=True),
        sa.Column("recipe_name", sa.String(), nullable=True),
        sa.Column("leftover_of_slot_id", sa.Integer(), nullable=True),
        sa.Column("save_status", sa.String(), server_default="pending", nullable=False),
        sa.Column("save_error", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["leftover_of_slot_id"], ["plan_slots.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id", "date", "meal", name="uq_plan_slots_day_meal"),
    )

    op.create_table(
        "recipe_cache",
        sa.Column("mealie_id", sa.String(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("servings", sa.Integer(), nullable=True),
        sa.Column("org_url", sa.String(), nullable=True),
        sa.Column("date_updated", sa.String(), nullable=True),
        sa.Column("ingredient_keys", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("mealie_id"),
    )


def downgrade() -> None:
    op.drop_table("recipe_cache")
    op.drop_table("plan_slots")
    op.drop_table("plans")
    op.drop_table("app_settings")
