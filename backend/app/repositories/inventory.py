
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import Inventory


def get_inventory(
    db: Session,
    business_id: UUID,
) -> list[Inventory]:
    """Retrieve all inventory records belonging to a business."""

    statement = (
        select(Inventory)
        .where(Inventory.business_id == business_id)
        .order_by(Inventory.updated_at.desc())
    )

    return list(db.scalars(statement).all())


def get_inventory_by_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> Inventory | None:
    """Retrieve inventory for a product within a specific business."""

    statement = select(Inventory).where(
        Inventory.business_id == business_id,
        Inventory.product_id == product_id,
    )

    return db.scalar(statement)


def get_inventory_by_product_for_update(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> Inventory | None:
    """Retrieve and lock an inventory record for an update."""

    statement = (
        select(Inventory)
        .where(
            Inventory.business_id == business_id,
            Inventory.product_id == product_id,
        )
        .with_for_update()
    )

    return db.scalar(statement)


def create_inventory(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> Inventory:
    """Create an initial inventory record for a product."""

    inventory = Inventory(
        business_id=business_id,
        product_id=product_id,
    )

    db.add(inventory)
    db.flush()

    return inventory
