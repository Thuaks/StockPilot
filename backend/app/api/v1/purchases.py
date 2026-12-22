
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_membership,
    require_roles,
)
from app.core.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.db.session import get_db
from app.models.business_membership import BusinessMembership
from app.schemas.pagination import PaginatedResponse
from app.schemas.purchase import (
    PurchaseCreate,
    PurchaseReceiveRequest,
    PurchaseResponse,
    PurchaseUpdate,
)
from app.services.purchase import (
    PurchaseAlreadyCompletedError,
    PurchaseCancelledError,
    PurchaseItemNotFoundError,
    PurchaseNotDeletableError,
    PurchaseNotEditableError,
    PurchaseNotFoundError,
    PurchaseNumberConflictError,
    PurchaseProductNotFoundError,
    PurchaseQuantityExceededError,
    PurchaseSupplierNotFoundError,
    create_purchase,
    delete_purchase,
    get_purchase,
    get_purchases,
    receive_purchase,
    update_purchase,
)


router = APIRouter(
    prefix="/purchases",
    tags=["Purchases"],
)


def get_request_ip(request: Request) -> str | None:
    """Return the direct client IP address when available."""

    if request.client is None:
        return None

    return request.client.host


@router.get(
    "",
    response_model=PaginatedResponse[PurchaseResponse],
)
def list_purchases(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(
        default=DEFAULT_PAGE_SIZE,
        ge=1,
        le=MAX_PAGE_SIZE,
    ),
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """List purchases belonging to the selected business."""

    return get_purchases(
        db=db,
        business_id=membership.business_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{purchase_id}",
    response_model=PurchaseResponse,
)
def retrieve_purchase(
    purchase_id: UUID,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """Retrieve one purchase belonging to the selected business."""

    try:
        return get_purchase(
            db=db,
            business_id=membership.business_id,
            purchase_id=purchase_id,
        )

    except PurchaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=PurchaseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_purchase(
    payload: PurchaseCreate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Create a purchase for the selected business."""

    try:
        return create_purchase(
            db=db,
            business_id=membership.business_id,
            created_by=membership.user_id,
            purchase_data=payload.model_dump(),
            ip_address=get_request_ip(request),
        )

    except PurchaseSupplierNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseNumberConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{purchase_id}",
    response_model=PurchaseResponse,
)
def update_existing_purchase(
    purchase_id: UUID,
    payload: PurchaseUpdate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Update a draft purchase belonging to the selected business."""

    try:
        return update_purchase(
            db=db,
            business_id=membership.business_id,
            purchase_id=purchase_id,
            update_data=payload.model_dump(
                exclude_unset=True
            ),
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except PurchaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseSupplierNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseNotEditableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{purchase_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_existing_purchase(
    purchase_id: UUID,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Delete a draft purchase belonging to the selected business."""

    try:
        delete_purchase(
            db=db,
            business_id=membership.business_id,
            purchase_id=purchase_id,
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except PurchaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseNotDeletableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/{purchase_id}/receive",
    response_model=PurchaseResponse,
)
def receive_purchase_items(
    purchase_id: UUID,
    payload: PurchaseReceiveRequest,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Record received quantities for a purchase."""

    try:
        return receive_purchase(
            db=db,
            business_id=membership.business_id,
            purchase_id=purchase_id,
            received_by=membership.user_id,
            receive_data=payload.model_dump(),
            ip_address=get_request_ip(request),
        )

    except PurchaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseItemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except PurchaseQuantityExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except PurchaseCancelledError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except PurchaseAlreadyCompletedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
