
"""enforce sale item tenant integrity

Revision ID: 0fb24cbcece9
Revises: bb70ccdc2ef5
Create Date: 2026-12-15 20:24:44.769630

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0fb24cbcece9"
down_revision: Union[str, Sequence[str], None] = "bb70ccdc2ef5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # Remove the original individual foreign keys.
    op.drop_constraint(
        "sale_items_sale_id_fkey",
        "sale_items",
        type_="foreignkey",
    )

    op.drop_constraint(
        "sale_items_product_id_fkey",
        "sale_items",
        type_="foreignkey",
    )

    # Create the referenced unique constraint first.
    op.create_unique_constraint(
        "uq_sales_business_id_id",
        "sales",
        ["business_id", "id"],
    )

    # Enforce that sale items and their sales belong to the same business.
    op.create_foreign_key(
        "fk_sale_items_business_sale",
        "sale_items",
        "sales",
        ["business_id", "sale_id"],
        ["business_id", "id"],
        ondelete="CASCADE",
    )

    # Enforce that sale items and their products belong to the same business.
    op.create_foreign_key(
        "fk_sale_items_business_product",
        "sale_items",
        "products",
        ["business_id", "product_id"],
        ["business_id", "id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    """Downgrade schema."""

    # Remove composite foreign keys first.
    op.drop_constraint(
        "fk_sale_items_business_product",
        "sale_items",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_sale_items_business_sale",
        "sale_items",
        type_="foreignkey",
    )

    # Remove the unique constraint after its dependent foreign key.
    op.drop_constraint(
        "uq_sales_business_id_id",
        "sales",
        type_="unique",
    )

    # Restore the original individual foreign keys.
    op.create_foreign_key(
        "sale_items_product_id_fkey",
        "sale_items",
        "products",
        ["product_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "sale_items_sale_id_fkey",
        "sale_items",
        "sales",
        ["sale_id"],
        ["id"],
        ondelete="CASCADE",
    )
