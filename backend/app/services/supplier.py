
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.supplier import Supplier
from app.repositories import supplier as supplier_repository


class SupplierNotFoundError(Exception):
    """Raised when a supplier does not exist in a business."""


class SupplierHasPurchasesError(Exception):
    """Raised when a supplier is referenced by purchase records."""


def get_suppliers(
    db: Session,
    business_id: UUID,
) -> list[Supplier]:
    """Retrieve all suppliers belonging to a business."""

    return supplier_repository.get_suppliers(
        db,
        business_id,
    )


def get_supplier(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
) -> Supplier:
    """Retrieve one supplier belonging to a business."""

    supplier = supplier_repository.get_supplier_by_id(
        db,
        business_id,
        supplier_id,
    )

    if supplier is None:
        raise SupplierNotFoundError("Supplier not found.")

    return supplier


def create_supplier(
    db: Session,
    business_id: UUID,
    name: str,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
) -> Supplier:
    """Create a supplier for a business."""

    try:
        supplier = supplier_repository.create_supplier(
            db=db,
            business_id=business_id,
            name=name,
            email=email,
            phone=phone,
            address=address,
        )

        db.commit()
        db.refresh(supplier)

        return supplier

    except IntegrityError:
        db.rollback()
        raise


def update_supplier(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
    update_data: dict,
) -> Supplier:
    """Update a supplier belonging to a business."""

    supplier = get_supplier(
        db,
        business_id,
        supplier_id,
    )

    try:
        supplier = supplier_repository.update_supplier(
            db,
            supplier,
            update_data,
        )

        db.commit()
        db.refresh(supplier)

        return supplier

    except IntegrityError:
        db.rollback()
        raise


def delete_supplier(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
) -> None:
    """Delete a supplier if no purchase records reference it."""

    supplier = get_supplier(
        db,
        business_id,
        supplier_id,
    )

    try:
        with db.begin_nested():
            supplier_repository.delete_supplier(
                db,
                supplier,
            )

    except IntegrityError as exc:
        raise SupplierHasPurchasesError(
            "This supplier cannot be deleted because purchase records reference it."
        ) from exc

    db.commit()
