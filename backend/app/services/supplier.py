
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.supplier import Supplier
from app.repositories import supplier as supplier_repository
from app.services.audit import create_audit_log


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
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Supplier:
    """Create a supplier and record the action in the same transaction."""

    try:
        supplier = supplier_repository.create_supplier(
            db=db,
            business_id=business_id,
            name=name,
            email=email,
            phone=phone,
            address=address,
        )

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="SUPPLIER_CREATED",
            entity_type="Supplier",
            entity_id=supplier.id,
            details={
                "name": supplier.name,
                "email": supplier.email,
                "phone": supplier.phone,
                "address": supplier.address,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(supplier)

        return supplier

    except Exception:
        db.rollback()
        raise


def update_supplier(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
    update_data: dict,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Supplier:
    """Update a supplier and record its changes."""

    supplier = get_supplier(
        db,
        business_id,
        supplier_id,
    )

    changes = {}

    for field in ("name", "email", "phone", "address"):
        if field in update_data:
            changes[field] = {
                "old": getattr(supplier, field),
                "new": update_data[field],
            }

    try:
        supplier = supplier_repository.update_supplier(
            db,
            supplier,
            update_data,
        )

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="SUPPLIER_UPDATED",
            entity_type="Supplier",
            entity_id=supplier.id,
            details={
                "name": supplier.name,
                "changes": changes,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(supplier)

        return supplier

    except Exception:
        db.rollback()
        raise


def delete_supplier(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> None:
    """Delete a supplier if no purchase records reference it."""

    supplier = get_supplier(
        db,
        business_id,
        supplier_id,
    )

    supplier_details = {
        "name": supplier.name,
        "email": supplier.email,
        "phone": supplier.phone,
        "address": supplier.address,
    }

    try:
        # Use a savepoint so a failed deletion does not leave
        # the surrounding database transaction unusable.
        with db.begin_nested():
            supplier_repository.delete_supplier(
                db,
                supplier,
            )

    except IntegrityError as exc:
        raise SupplierHasPurchasesError(
            "This supplier cannot be deleted because purchase records reference it."
        ) from exc

    try:
        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="SUPPLIER_DELETED",
            entity_type="Supplier",
            entity_id=supplier.id,
            details=supplier_details,
            ip_address=ip_address,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
