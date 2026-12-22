
from datetime import date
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
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseResponse,
    ExpenseUpdate,
)
from app.schemas.pagination import PaginatedResponse
from app.services.expense import (
    ExpenseNotFoundError,
    create_expense,
    delete_expense,
    get_expense,
    get_expenses,
    update_expense,
)


router = APIRouter(
    prefix="/expenses",
    tags=["Expenses"],
)


def get_request_ip(request: Request) -> str | None:
    """Return the direct client IP address when available."""

    if request.client is None:
        return None

    return request.client.host


@router.get(
    "",
    response_model=PaginatedResponse[ExpenseResponse],
)
def list_expenses(
    category: str | None = Query(default=None, min_length=1, max_length=100),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(
        default=DEFAULT_PAGE_SIZE,
        ge=1,
        le=MAX_PAGE_SIZE,
    ),
    membership: BusinessMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    """List paginated expenses belonging to the selected business."""

    if category is not None:
        category = category.strip()

        if not category:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Category cannot be empty.",
            )

    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Start date cannot be later than end date.",
        )

    return get_expenses(
        db=db,
        business_id=membership.business_id,
        category=category,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{expense_id}",
    response_model=ExpenseResponse,
)
def retrieve_expense(
    expense_id: UUID,
    membership: BusinessMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    """Retrieve one expense belonging to the selected business."""

    try:
        return get_expense(
            db=db,
            business_id=membership.business_id,
            expense_id=expense_id,
        )

    except ExpenseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_expense(
    payload: ExpenseCreate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Create an expense for the selected business."""

    return create_expense(
        db=db,
        business_id=membership.business_id,
        category=payload.category,
        description=payload.description,
        amount=payload.amount,
        expense_date=payload.expense_date,
        payment_method=payload.payment_method,
        created_by=membership.user_id,
        ip_address=get_request_ip(request),
    )


@router.patch(
    "/{expense_id}",
    response_model=ExpenseResponse,
)
def update_existing_expense(
    expense_id: UUID,
    payload: ExpenseUpdate,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Update an expense belonging to the selected business."""

    try:
        return update_expense(
            db=db,
            business_id=membership.business_id,
            expense_id=expense_id,
            update_data=payload.model_dump(exclude_unset=True),
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except ExpenseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_existing_expense(
    expense_id: UUID,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Delete an expense belonging to the selected business."""

    try:
        delete_expense(
            db=db,
            business_id=membership.business_id,
            expense_id=expense_id,
            actor_user_id=membership.user_id,
            ip_address=get_request_ip(request),
        )

    except ExpenseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
