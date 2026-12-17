
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_membership,
    require_roles,
)
from app.db.session import get_db
from app.models.business_membership import BusinessMembership
from app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
)
from app.services.category import (
    CategoryNameConflictError,
    CategoryNotFoundError,
    create_category,
    delete_category,
    get_categories,
    get_category,
    update_category,
)


router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
)


@router.get(
    "",
    response_model=list[CategoryResponse],
)
def list_categories(
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """List categories belonging to the selected business."""

    return get_categories(
        db=db,
        business_id=membership.business_id,
    )


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
)
def retrieve_category(
    category_id: UUID,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """Retrieve one category belonging to the selected business."""

    try:
        return get_category(
            db=db,
            business_id=membership.business_id,
            category_id=category_id,
        )

    except CategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_category(
    payload: CategoryCreate,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Create a category for the selected business."""

    try:
        return create_category(
            db=db,
            business_id=membership.business_id,
            name=payload.name,
            description=payload.description,
        )

    except CategoryNameConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
)
def update_existing_category(
    category_id: UUID,
    payload: CategoryUpdate,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Update a category belonging to the selected business."""

    try:
        return update_category(
            db=db,
            business_id=membership.business_id,
            category_id=category_id,
            update_data=payload.model_dump(
                exclude_unset=True
            ),
        )

    except CategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CategoryNameConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_existing_category(
    category_id: UUID,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Delete a category belonging to the selected business."""

    try:
        delete_category(
            db=db,
            business_id=membership.business_id,
            category_id=category_id,
        )

    except CategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
