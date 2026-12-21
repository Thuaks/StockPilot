
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.repositories import customer as customer_repository
from app.services.audit import create_audit_log


AUDITABLE_CUSTOMER_FIELDS = (
    "name",
    "email",
    "phone",
    "address",
)


class CustomerNotFoundError(Exception):
    """Raised when a customer does not exist in a business."""


def get_customers(
    db: Session,
    business_id: UUID,
) -> list[Customer]:
    """Retrieve all customers belonging to a business."""

    return customer_repository.get_customers(
        db,
        business_id,
    )


def get_customer(
    db: Session,
    business_id: UUID,
    customer_id: UUID,
) -> Customer:
    """Retrieve one customer belonging to a business."""

    customer = customer_repository.get_customer_by_id(
        db,
        business_id,
        customer_id,
    )

    if customer is None:
        raise CustomerNotFoundError("Customer not found.")

    return customer


def create_customer(
    db: Session,
    business_id: UUID,
    name: str,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Customer:
    """Create a customer and its audit record atomically."""

    try:
        customer = customer_repository.create_customer(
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
            action="CUSTOMER_CREATED",
            entity_type="Customer",
            entity_id=customer.id,
            details={
                "name": customer.name,
                "email": customer.email,
                "phone": customer.phone,
                "address": customer.address,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(customer)

        return customer

    except Exception:
        db.rollback()
        raise


def update_customer(
    db: Session,
    business_id: UUID,
    customer_id: UUID,
    update_data: dict,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Customer:
    """Update a customer and record the changes atomically."""

    customer = get_customer(
        db,
        business_id,
        customer_id,
    )

    try:
        changes = {}

        for field in AUDITABLE_CUSTOMER_FIELDS:
            if field in update_data:
                old_value = getattr(customer, field)
                new_value = update_data[field]

                if old_value != new_value:
                    changes[field] = {
                        "old": old_value,
                        "new": new_value,
                    }

        customer = customer_repository.update_customer(
            db,
            customer,
            update_data,
        )

        if changes:
            create_audit_log(
                db=db,
                user_id=actor_user_id,
                business_id=business_id,
                action="CUSTOMER_UPDATED",
                entity_type="Customer",
                entity_id=customer.id,
                details={
                    "name": customer.name,
                    "changes": changes,
                },
                ip_address=ip_address,
            )

        db.commit()
        db.refresh(customer)

        return customer

    except Exception:
        db.rollback()
        raise


def delete_customer(
    db: Session,
    business_id: UUID,
    customer_id: UUID,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> None:
    """Delete a customer while preserving historical sales."""

    customer = get_customer(
        db,
        business_id,
        customer_id,
    )

    customer_details = {
        "name": customer.name,
        "email": customer.email,
        "phone": customer.phone,
        "address": customer.address,
    }

    try:
        customer_repository.delete_customer(
            db,
            customer,
        )

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="CUSTOMER_DELETED",
            entity_type="Customer",
            entity_id=customer_id,
            details=customer_details,
            ip_address=ip_address,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
