"""refine product and inventory constraints

Revision ID: f4cc88ec1484
Revises: e2e700e15d35
Create Date: 2026-12-15 19:15:20.112170

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f4cc88ec1484'
down_revision: Union[str, Sequence[str], None] = 'e2e700e15d35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    # Rename the column to preserve existing inventory quantities.
    op.alter_column(
        "inventory",
        "quantity",
        new_column_name="quantity_on_hand",
        existing_type=sa.Numeric(precision=14, scale=3),
        existing_nullable=False,
    )

    # Remove the old individual product foreign key.
    op.drop_constraint(
        "inventory_product_id_fkey",
        "inventory",
        type_="foreignkey",
    )

    # Create the referenced unique constraint FIRST.
    op.create_unique_constraint(
        "uq_products_business_id_id",
        "products",
        ["business_id", "id"],
    )

    # Now create the composite foreign key.
    op.create_foreign_key(
        "fk_inventory_business_product",
        "inventory",
        "products",
        ["business_id", "product_id"],
        ["business_id", "id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_inventory_business_product",
        "inventory",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_products_business_id_id",
        "products",
        type_="unique",
    )

    op.create_foreign_key(
        "inventory_product_id_fkey",
        "inventory",
        "products",
        ["product_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.alter_column(
        "inventory",
        "quantity_on_hand",
        new_column_name="quantity",
        existing_type=sa.Numeric(precision=14, scale=3),
        existing_nullable=False,
    )
