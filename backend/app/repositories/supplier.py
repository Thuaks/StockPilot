
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.supplier import Supplier


def get_suppliers(
    db: Session,
    business_id: UUID,
) -> list[Supplier]:
    """Retrieve all suppliers belonging to a business."""

    statement = (
        select(Supplier)
        .where(Supplier.business_id == business_id)
        .order_by(Supplier.name.asc())
    )

    return list(db.scalars(statement).all())


def get_supplier_by_id(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
) -> Supplier | None:
    """Retrieve a supplier within a specific business."""

    statement = select(Supplier).where(
        Supplier.id == supplier_id,
        Supplier.business_id == business_id,
    )

    return db.scalar(statement)


def create_supplier(
    db: Session,
    business_id: UUID,
    name: str,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
) -> Supplier:
    """Create a supplier for a specific business."""

    supplier = Supplier(
        business_id=business_id,
        name=name,
        email=email,
        phone=phone,
        address=address,
    )

    db.add(supplier)
    db.flush()

    return supplier


def update_supplier(
    db: Session,
    supplier: Supplier,
    update_data: dict,
) -> Supplier:
    """Update the supplied supplier fields."""

    for field, value in update_data.items():
        setattr(supplier, field, value)

    db.flush()

    return supplier


def delete_supplier(
    db: Session,
    supplier: Supplier,
) -> None:
    """Delete a supplier."""

    db.delete(supplier)
    db.flush()
