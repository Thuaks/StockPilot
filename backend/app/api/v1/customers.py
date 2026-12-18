
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_membership,
    require_roles,
)
from app.db.session import get_db
from app.models.business_membership import BusinessMembership
from app.schemas.customer import (
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
)
from app.services.customer import (
    CustomerNotFoundError,
    create_customer,
    delete_customer,
    get_customer,
    get_customers,
    update_customer,
)


router = APIRouter(
    prefix="/customers",
    tags=["Customers"],
)


@router.get(
    "",
    response_model=list[CustomerResponse],
)
def list_customers(
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """List customers belonging to the selected business."""

    return get_customers(
        db=db,
        business_id=membership.business_id,
    )


@router.get(
    "/{customer_id}",
    response_model=CustomerResponse,
)
def retrieve_customer(
    customer_id: UUID,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """Retrieve one customer belonging to the selected business."""

    try:
        return get_customer(
            db=db,
            business_id=membership.business_id,
            customer_id=customer_id,
        )

    except CustomerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_customer(
    payload: CustomerCreate,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Create a customer for the selected business."""

    return create_customer(
        db=db,
        business_id=membership.business_id,
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        address=payload.address,
    )


@router.patch(
    "/{customer_id}",
    response_model=CustomerResponse,
)
def update_existing_customer(
    customer_id: UUID,
    payload: CustomerUpdate,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Update a customer belonging to the selected business."""

    try:
        return update_customer(
            db=db,
            business_id=membership.business_id,
            customer_id=customer_id,
            update_data=payload.model_dump(
                exclude_unset=True
            ),
        )

    except CustomerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{customer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_existing_customer(
    customer_id: UUID,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Delete a customer while preserving historical sales."""

    try:
        delete_customer(
            db=db,
            business_id=membership.business_id,
            customer_id=customer_id,
        )

    except CustomerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
