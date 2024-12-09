"""Initial price_list_generations table.

Revision ID: 001
Revises:
Create Date: 2026-06-29

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "price_list_generations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("hotel_id", sa.String(length=64), nullable=False),
        sa.Column("program_id", sa.String(length=64), nullable=False),
        sa.Column("raw_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "processing",
                "completed",
                "failed",
                name="generation_status",
                native_enum=False,
            ),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hotel_id", "program_id", name="uq_hotel_program"),
    )
    op.create_index("ix_price_list_generations_hotel_id", "price_list_generations", ["hotel_id"])
    op.create_index("ix_price_list_generations_program_id", "price_list_generations", ["program_id"])
    op.create_index("ix_price_list_generations_status", "price_list_generations", ["status"])


def downgrade() -> None:
    op.drop_index("ix_price_list_generations_status", table_name="price_list_generations")
    op.drop_index("ix_price_list_generations_program_id", table_name="price_list_generations")
    op.drop_index("ix_price_list_generations_hotel_id", table_name="price_list_generations")
    op.drop_table("price_list_generations")
