
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.business import BusinessCreate, BusinessResponse
from app.services.business import (
    BusinessCreationError,
    create_user_business,
    list_user_businesses,
)


router = APIRouter(
    prefix="/businesses",
    tags=["Businesses"],
)


def get_request_ip(request: Request) -> str | None:
    """Return the direct client's IP address when available."""

    if request.client is None:
        return None

    return request.client.host


@router.get(
    "",
    response_model=list[BusinessResponse],
)
def list_businesses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List businesses where the authenticated user has active membership."""

    return [
        {
            **business.__dict__,
            "role": role,
        }
        for business, role in list_user_businesses(
            db=db,
            user_id=current_user.id,
        )
    ]


@router.post(
    "",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_business(
    payload: BusinessCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a business and assign the authenticated user as its Owner."""

    try:
        business = create_user_business(
            db=db,
            user_id=current_user.id,
            business_data=payload.model_dump(),
            ip_address=get_request_ip(request),
        )

        return {
            **business.__dict__,
            "role": "Owner",
        }

    except BusinessCreationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
