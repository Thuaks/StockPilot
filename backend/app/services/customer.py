
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.repositories import customer as customer_repository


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
) -> Customer:
    """Create a customer for a business."""

    try:
        customer = customer_repository.create_customer(
            db=db,
            business_id=business_id,
            name=name,
            email=email,
            phone=phone,
            address=address,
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
) -> Customer:
    """Update a customer belonging to a business."""

    customer = get_customer(
        db,
        business_id,
        customer_id,
    )

    try:
        customer = customer_repository.update_customer(
            db,
            customer,
            update_data,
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
) -> None:
    """Delete a customer while preserving historical sales."""

    customer = get_customer(
        db,
        business_id,
        customer_id,
    )

    try:
        customer_repository.delete_customer(
            db,
            customer,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
