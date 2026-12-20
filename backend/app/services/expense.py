
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.expense import Expense
from app.repositories import expense as expense_repository
from app.schemas.expense import ExpenseResponse
from app.schemas.pagination import PaginatedResponse


class ExpenseNotFoundError(Exception):
    """Raised when an expense does not exist in a business."""


def get_expenses(
    db: Session,
    business_id: UUID,
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ExpenseResponse]:
    """Retrieve a paginated list of expenses belonging to a business."""

    expenses, total = expense_repository.get_expenses(
        db=db,
        business_id=business_id,
        category=category,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[ExpenseResponse].create(
        items=expenses,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_expense(
    db: Session,
    business_id: UUID,
    expense_id: UUID,
) -> Expense:
    """Retrieve one expense belonging to a business."""

    expense = expense_repository.get_expense_by_id(
        db,
        business_id,
        expense_id,
    )

    if expense is None:
        raise ExpenseNotFoundError("Expense not found.")

    return expense


def create_expense(
    db: Session,
    business_id: UUID,
    category: str,
    amount: Decimal,
    expense_date: date,
    payment_method: str,
    created_by: UUID,
    description: str | None = None,
) -> Expense:
    """Create an expense for a business."""

    try:
        expense = expense_repository.create_expense(
            db=db,
            business_id=business_id,
            category=category,
            amount=amount,
            expense_date=expense_date,
            payment_method=payment_method,
            created_by=created_by,
            description=description,
        )

        db.commit()
        db.refresh(expense)

        return expense

    except Exception:
        db.rollback()
        raise


def update_expense(
    db: Session,
    business_id: UUID,
    expense_id: UUID,
    update_data: dict,
) -> Expense:
    """Update an expense belonging to a business."""

    expense = get_expense(
        db,
        business_id,
        expense_id,
    )

    try:
        expense = expense_repository.update_expense(
            db,
            expense,
            update_data,
        )

        db.commit()
        db.refresh(expense)

        return expense

    except Exception:
        db.rollback()
        raise


def delete_expense(
    db: Session,
    business_id: UUID,
    expense_id: UUID,
) -> None:
    """Delete an expense belonging to a business."""

    expense = get_expense(
        db,
        business_id,
        expense_id,
    )

    try:
        expense_repository.delete_expense(
            db,
            expense,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
