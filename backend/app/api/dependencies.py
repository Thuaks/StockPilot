from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.user import User


bearer_scheme = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Retrieve the active user associated with an access token."""

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise credentials_exception

    subject = payload.get("sub")

    try:
        user_id = UUID(subject)
    except (ValueError, TypeError, AttributeError):
        raise credentials_exception

    statement = select(User).where(
        User.id == user_id
    )

    user = db.scalar(statement)

    if user is None or not user.is_active:
        raise credentials_exception

    return user


def get_current_membership(
    business_id: UUID = Header(alias="X-Business-ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BusinessMembership:
    """
    Retrieve the authenticated user's active membership
    in an active business.
    """

    statement = (
        select(BusinessMembership)
        .join(
            Business,
            Business.id == BusinessMembership.business_id,
        )
        .where(
            BusinessMembership.business_id == business_id,
            BusinessMembership.user_id == current_user.id,
            BusinessMembership.is_active.is_(True),
            Business.is_active.is_(True),
        )
    )

    membership = db.scalar(statement)

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have an active membership in this business.",
        )

    return membership


def get_current_business(
    membership: BusinessMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
) -> Business:
    """
    Retrieve the active business associated with
    the authenticated user's membership.
    """

    statement = select(Business).where(
        Business.id == membership.business_id,
        Business.is_active.is_(True),
    )

    business = db.scalar(statement)

    if business is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This business is inactive or unavailable.",
        )

    return business


def require_roles(*allowed_roles: str):
    """
    Create a dependency that restricts access
    to specified business membership roles.
    """

    def role_checker(
        membership: BusinessMembership = Depends(get_current_membership),
    ) -> BusinessMembership:
        if membership.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return membership

    return role_checker
