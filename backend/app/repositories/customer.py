
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer


def get_customers(
    db: Session,
    business_id: UUID,
) -> list[Customer]:
    """Retrieve all customers belonging to a business."""

    statement = (
        select(Customer)
        .where(Customer.business_id == business_id)
        .order_by(Customer.name.asc())
    )

    return list(db.scalars(statement).all())


def get_customer_by_id(
    db: Session,
    business_id: UUID,
    customer_id: UUID,
) -> Customer | None:
    """Retrieve a customer within a specific business."""

    statement = select(Customer).where(
        Customer.id == customer_id,
        Customer.business_id == business_id,
    )

    return db.scalar(statement)


def create_customer(
    db: Session,
    business_id: UUID,
    name: str,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
) -> Customer:
    """Create a customer for a specific business."""

    customer = Customer(
        business_id=business_id,
        name=name,
        email=email,
        phone=phone,
        address=address,
    )

    db.add(customer)
    db.flush()

    return customer


def update_customer(
    db: Session,
    customer: Customer,
    update_data: dict,
) -> Customer:
    """Update the supplied customer fields."""

    for field, value in update_data.items():
        setattr(customer, field, value)

    db.flush()

    return customer


def delete_customer(
    db: Session,
    customer: Customer,
) -> None:
    """Delete a customer."""

    db.delete(customer)
    db.flush()
