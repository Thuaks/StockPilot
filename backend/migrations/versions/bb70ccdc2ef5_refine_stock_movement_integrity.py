
"""refine stock movement integrity

Revision ID: bb70ccdc2ef5
Revises: f4cc88ec1484
Create Date: 2026-12-15 19:50:03.140652

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "bb70ccdc2ef5"
down_revision: Union[str, Sequence[str], None] = "f4cc88ec1484"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # Add structured references and movement creator.
    op.add_column(
        "stock_movements",
        sa.Column("reference_type", sa.String(length=30), nullable=True),
    )
    op.add_column(
        "stock_movements",
        sa.Column("reference_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "stock_movements",
        sa.Column("created_by", sa.Uuid(), nullable=True),
    )

    # Replace the product-only foreign key with tenant-safe constraints.
    op.drop_constraint(
        "stock_movements_product_id_fkey",
        "stock_movements",
        type_="foreignkey",
    )

    op.create_foreign_key(
        "fk_stock_movements_created_by_user",
        "stock_movements",
        "users",
        ["created_by"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_foreign_key(
        "fk_stock_movements_business_product",
        "stock_movements",
        "products",
        ["business_id", "product_id"],
        ["business_id", "id"],
        ondelete="CASCADE",
    )

    # No existing movement records need the legacy reference column.
    op.drop_column("stock_movements", "reference")


def downgrade() -> None:
    """Downgrade schema."""

    # Restore the original reference column.
    op.add_column(
        "stock_movements",
        sa.Column(
            "reference",
            sa.String(length=100),
            nullable=True,
        ),
    )

    # Remove the new foreign keys.
    op.drop_constraint(
        "fk_stock_movements_business_product",
        "stock_movements",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_stock_movements_created_by_user",
        "stock_movements",
        type_="foreignkey",
    )

    # Restore the original product foreign key.
    op.create_foreign_key(
        "stock_movements_product_id_fkey",
        "stock_movements",
        "products",
        ["product_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # Remove the newly introduced columns.
    op.drop_column("stock_movements", "created_by")
    op.drop_column("stock_movements", "reference_id")
    op.drop_column("stock_movements", "reference_type")
