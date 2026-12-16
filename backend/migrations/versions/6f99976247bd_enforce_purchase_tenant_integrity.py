"""enforce purchase tenant integrity

Revision ID: 6f99976247bd
Revises: e127623da11b
Create Date: 2026-12-16 08:42:43.155412

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6f99976247bd'
down_revision: Union[str, Sequence[str], None] = 'e127623da11b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    """Upgrade schema."""

    # 1. Remove the existing individual foreign keys.
    op.drop_constraint(
        op.f("purchase_items_product_id_fkey"),
        "purchase_items",
        type_="foreignkey",
    )

    op.drop_constraint(
        op.f("purchase_items_purchase_id_fkey"),
        "purchase_items",
        type_="foreignkey",
    )

    op.drop_constraint(
        op.f("purchases_supplier_id_fkey"),
        "purchases",
        type_="foreignkey",
    )

    # 2. Create the unique constraints required by composite foreign keys.
    op.create_unique_constraint(
        "uq_suppliers_business_id_id",
        "suppliers",
        ["business_id", "id"],
    )

    op.create_unique_constraint(
        "uq_purchases_business_id_id",
        "purchases",
        ["business_id", "id"],
    )

    # 3. Create the composite foreign keys.
    op.create_foreign_key(
        "fk_purchases_business_supplier",
        "purchases",
        "suppliers",
        ["business_id", "supplier_id"],
        ["business_id", "id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "fk_purchase_items_business_purchase",
        "purchase_items",
        "purchases",
        ["business_id", "purchase_id"],
        ["business_id", "id"],
        ondelete="CASCADE",
    )

    op.create_foreign_key(
        "fk_purchase_items_business_product",
        "purchase_items",
        "products",
        ["business_id", "product_id"],
        ["business_id", "id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    """Downgrade schema."""

    # 1. Remove the composite foreign keys.
    op.drop_constraint(
        "fk_purchase_items_business_product",
        "purchase_items",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_purchase_items_business_purchase",
        "purchase_items",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_purchases_business_supplier",
        "purchases",
        type_="foreignkey",
    )

    # 2. Restore the original individual foreign keys.
    op.create_foreign_key(
        op.f("purchases_supplier_id_fkey"),
        "purchases",
        "suppliers",
        ["supplier_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        op.f("purchase_items_purchase_id_fkey"),
        "purchase_items",
        "purchases",
        ["purchase_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_foreign_key(
        op.f("purchase_items_product_id_fkey"),
        "purchase_items",
        "products",
        ["product_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    # 3. Remove the composite unique constraints.
    op.drop_constraint(
        "uq_purchases_business_id_id",
        "purchases",
        type_="unique",
    )

    op.drop_constraint(
        "uq_suppliers_business_id_id",
        "suppliers",
        type_="unique",
    )

