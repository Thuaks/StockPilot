
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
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
    )


@router.patch(
    "/{supplier_id}",
    response_model=SupplierResponse,
)
def update_existing_supplier(
    supplier_id: UUID,
    payload: SupplierUpdate,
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
