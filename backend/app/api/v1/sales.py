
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
from app.schemas.sale import (
    PaymentCreate,
    SaleCreate,
    SaleResponse,
    SaleUpdate,
)
from app.services.sale import (
    SaleAlreadyCompletedError,
    SaleCustomerNotFoundError,
    SaleDiscountExceededError,
    SaleInsufficientStockError,
    SaleNotCompletableError,
    SaleNotDeletableError,
    SaleNotEditableError,
    SaleNotFoundError,
    SaleNumberConflictError,
    SaleOverpaymentError,
    SalePaymentNotAllowedError,
    SaleProductNotFoundError,
    complete_sale,
    create_sale,
    delete_sale,
    get_sale,
    get_sales,
    record_payment,
    update_sale,
)


router = APIRouter(
    prefix="/sales",
    tags=["Sales"],
)


def get_request_ip(request: Request) -> str | None:
    """Return the direct client IP address when available."""

    if request.client is None:
        return None

    return request.client.host


@router.get(
    "",
    response_model=PaginatedResponse[SaleResponse],
)
def list_sales(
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
    """List sales belonging to the selected business."""

    return get_sales(
        db=db,
        business_id=membership.business_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{sale_id}",
    response_model=SaleResponse,
)
def retrieve_sale(
    sale_id: UUID,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """Retrieve one sale belonging to the selected business."""

    try:
        return get_sale(
            db=db,
            business_id=membership.business_id,
            sale_id=sale_id,
        )

    except SaleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=SaleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_sale(
    payload: SaleCreate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager", "Staff")
    ),
    db: Session = Depends(get_db),
):
    """Create a draft sale for the selected business."""

    try:
        return create_sale(
            db=db,
            business_id=membership.business_id,
            created_by=membership.user_id,
            sale_data=payload.model_dump(),
            ip_address=get_request_ip(request),
        )

    except SaleCustomerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleNumberConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except SaleDiscountExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{sale_id}",
    response_model=SaleResponse,
)
def update_existing_sale(
    sale_id: UUID,
    payload: SaleUpdate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Update a draft sale belonging to the selected business."""

    try:
        return update_sale(
            db=db,
            business_id=membership.business_id,
            sale_id=sale_id,
            update_data=payload.model_dump(
                exclude_unset=True
            ),
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except SaleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleCustomerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleNotEditableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except SaleDiscountExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{sale_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_existing_sale(
    sale_id: UUID,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Delete a draft sale belonging to the selected business."""

    try:
        delete_sale(
            db=db,
            business_id=membership.business_id,
            sale_id=sale_id,
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except SaleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleNotDeletableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/{sale_id}/complete",
    response_model=SaleResponse,
)
def complete_existing_sale(
    sale_id: UUID,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager", "Staff")
    ),
    db: Session = Depends(get_db),
):
    """Complete a sale and deduct the corresponding inventory."""

    try:
        return complete_sale(
            db=db,
            business_id=membership.business_id,
            sale_id=sale_id,
            completed_by=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except SaleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SaleAlreadyCompletedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except SaleNotCompletableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except SaleInsufficientStockError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/{sale_id}/payments",
    response_model=SaleResponse,
)
def add_sale_payment(
    sale_id: UUID,
    payload: PaymentCreate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager", "Staff")
    ),
    db: Session = Depends(get_db),
):
    """Record a payment against a completed sale."""

    try:
        return record_payment(
            db=db,
            business_id=membership.business_id,
            sale_id=sale_id,
            payment_data=payload.model_dump(),
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except SaleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SalePaymentNotAllowedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except SaleOverpaymentError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
