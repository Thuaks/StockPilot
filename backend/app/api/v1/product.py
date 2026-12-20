
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_membership,
    require_roles,
)
from app.db.session import get_db
from app.models.business_membership import BusinessMembership
from app.schemas.product import (
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from app.services.product import (
    ProductCategoryNotFoundError,
    ProductNotFoundError,
    ProductSKUConflictError,
    create_product,
    deactivate_product,
    get_product,
    get_products,
    update_product,
)


router = APIRouter(
    prefix="/products",
    tags=["Products"],
)


def get_request_ip(request: Request) -> str | None:
    """Return the direct client's IP address when available."""

    if request.client is None:
        return None

    return request.client.host


@router.get(
    "",
    response_model=list[ProductResponse],
)
def list_products(
    include_inactive: bool = False,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """List products belonging to the selected business."""

    return get_products(
        db=db,
        business_id=membership.business_id,
        include_inactive=include_inactive,
    )


@router.get(
    "/{product_id}",
    response_model=ProductResponse,
)
def retrieve_product(
    product_id: UUID,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """Retrieve one product belonging to the selected business."""

    try:
        return get_product(
            db=db,
            business_id=membership.business_id,
            product_id=product_id,
        )

    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_product(
    payload: ProductCreate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Create a product for the selected business."""

    try:
        return create_product(
            db=db,
            business_id=membership.business_id,
            product_data=payload.model_dump(),
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except ProductCategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ProductSKUConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{product_id}",
    response_model=ProductResponse,
)
def update_existing_product(
    product_id: UUID,
    payload: ProductUpdate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Update a product belonging to the selected business."""

    try:
        return update_product(
            db=db,
            business_id=membership.business_id,
            product_id=product_id,
            update_data=payload.model_dump(
                exclude_unset=True
            ),
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ProductCategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ProductSKUConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def deactivate_existing_product(
    product_id: UUID,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Deactivate a product without deleting its history."""

    try:
        deactivate_product(
            db=db,
            business_id=membership.business_id,
            product_id=product_id,
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
