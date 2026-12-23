
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.business_membership import BusinessMembership


def get_businesses_for_user(
    db: Session,
    user_id: UUID,
) -> list[tuple[Business, str]]:
    """Retrieve active businesses where the user has an active membership."""

    statement = (
        select(Business, BusinessMembership.role)
        .join(
            BusinessMembership,
            BusinessMembership.business_id == Business.id,
        )
        .where(
            BusinessMembership.user_id == user_id,
            BusinessMembership.is_active.is_(True),
            Business.is_active.is_(True),
        )
        .order_by(Business.name.asc())
    )

    return list(db.execute(statement).all())


def create_business(
    db: Session,
    name: str,
    business_type: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
    country: str | None = None,
    currency: str = "KES",
) -> Business:
    """Create a business."""

    business = Business(
        name=name,
        business_type=business_type,
        email=email,
        phone=phone,
        address=address,
        country=country,
        currency=currency,
    )

    db.add(business)
    db.flush()

    return business


def create_business_membership(
    db: Session,
    business_id: UUID,
    user_id: UUID,
    role: str = "Owner",
) -> BusinessMembership:
    """Create a user's membership in a business."""

    membership = BusinessMembership(
        business_id=business_id,
        user_id=user_id,
        role=role,
        is_active=True,
    )

    db.add(membership)
    db.flush()

    return membership
