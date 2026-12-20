
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_membership,
    require_roles,
)
from app.db.session import get_db
from app.models.business_membership import BusinessMembership
from app.schemas.supplier import (
    SupplierCreate,
    SupplierResponse,
    SupplierUpdate,
)
from app.services.supplier import (
    SupplierHasPurchasesError,
    SupplierNotFoundError,
    create_supplier,
    delete_supplier,
    get_supplier,
    get_suppliers,
    update_supplier,
)


router = APIRouter(
    prefix="/suppliers",
    tags=["Suppliers"],
)


def get_request_ip(request: Request) -> str | None:
    """Return the direct client's IP address when available."""

    if request.client is None:
        return None

    return request.client.host


@router.get(
    "",
    response_model=list[SupplierResponse],
)
def list_suppliers(
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """List suppliers belonging to the selected business."""

    return get_suppliers(
        db=db,
        business_id=membership.business_id,
    )


@router.get(
    "/{supplier_id}",
    response_model=SupplierResponse,
)
def retrieve_supplier(
    supplier_id: UUID,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """Retrieve one supplier belonging to the selected business."""

    try:
        return get_supplier(
            db=db,
            business_id=membership.business_id,
            supplier_id=supplier_id,
        )

    except SupplierNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_supplier(
    payload: SupplierCreate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Create a supplier for the selected business."""

    return create_supplier(
        db=db,
        business_id=membership.business_id,
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        address=payload.address,
        actor_user_id=membership.user_id,
        ip_address=get_request_ip(request),
    )


@router.patch(
    "/{supplier_id}",
    response_model=SupplierResponse,
)
def update_existing_supplier(
    supplier_id: UUID,
    payload: SupplierUpdate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Update a supplier belonging to the selected business."""

    try:
        return update_supplier(
            db=db,
            business_id=membership.business_id,
            supplier_id=supplier_id,
            update_data=payload.model_dump(
                exclude_unset=True
            ),
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except SupplierNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{supplier_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_existing_supplier(
    supplier_id: UUID,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Delete a supplier belonging to the selected business."""

    try:
        delete_supplier(
            db=db,
            business_id=membership.business_id,
            supplier_id=supplier_id,
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except SupplierNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except SupplierHasPurchasesError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
