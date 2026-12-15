
"""refine product model

Revision ID: e2e700e15d35
Revises: f12988219e7b
Create Date: 2026-12-15 18:55:23.184800

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e2e700e15d35"
down_revision: Union[str, Sequence[str], None] = "f12988219e7b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # Rename the existing column to preserve its data.
    op.alter_column(
        "products",
        "unit",
        new_column_name="unit_of_measure",
        existing_type=sa.String(length=30),
        existing_nullable=False,
    )

    # Add the product reorder threshold.
    op.add_column(
        "products",
        sa.Column(
            "reorder_level",
            sa.Numeric(precision=14, scale=3),
            server_default="0.000",
            nullable=False,
        ),
    )

    # Add data integrity constraints.
    op.create_check_constraint(
        "ck_products_cost_price_non_negative",
        "products",
        "cost_price >= 0",
    )

    op.create_check_constraint(
        "ck_products_selling_price_non_negative",
        "products",
        "selling_price >= 0",
    )

    op.create_check_constraint(
        "ck_products_reorder_level_non_negative",
        "products",
        "reorder_level >= 0",
    )


def downgrade() -> None:
    """Downgrade schema."""

    # Remove the constraints first.
    op.drop_constraint(
        "ck_products_reorder_level_non_negative",
        "products",
        type_="check",
    )

    op.drop_constraint(
        "ck_products_selling_price_non_negative",
        "products",
        type_="check",
    )

    op.drop_constraint(
        "ck_products_cost_price_non_negative",
        "products",
        type_="check",
    )

    # Remove the newly introduced column.
    op.drop_column("products", "reorder_level")

    # Restore the original column name without losing its data.
    op.alter_column(
        "products",
        "unit_of_measure",
        new_column_name="unit",
        existing_type=sa.String(length=30),
        existing_nullable=False,
    )
