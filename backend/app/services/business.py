
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.business import Business
from app.repositories.business import (
    create_business as create_business_record,
    create_business_membership,
    get_businesses_for_user,
)
from app.services.audit import create_audit_log


class BusinessCreationError(Exception):
    """Raised when business creation fails."""


def list_user_businesses(
    db: Session,
    user_id: UUID,
) -> list[tuple[Business, str]]:
    """List active businesses belonging to the user's active memberships."""

    return get_businesses_for_user(db, user_id)


def create_user_business(
    db: Session,
    user_id: UUID,
    business_data: dict,
    ip_address: str | None = None,
) -> Business:
    """Create a business and assign its creator the Owner role."""

    try:
        business = create_business_record(
            db=db,
            **business_data,
        )

        create_business_membership(
            db=db,
            business_id=business.id,
            user_id=user_id,
            role="Owner",
        )

        create_audit_log(
            db=db,
            user_id=user_id,
            action="BUSINESS_CREATED",
            entity_type="Business",
            entity_id=business.id,
            business_id=business.id,
            details={
                "name": business.name,
                "business_type": business.business_type,
                "currency": business.currency,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(business)

        return business

    except IntegrityError as exc:
        db.rollback()
        raise BusinessCreationError(
            "Business creation failed because of a database constraint."
        ) from exc

    except Exception:
        db.rollback()
        raise
