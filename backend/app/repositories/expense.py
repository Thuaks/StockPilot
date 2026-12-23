
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.pagination import get_offset
from app.models.expense import Expense


def get_expenses(
    db: Session,
    business_id: UUID,
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Expense], int]:
    """Retrieve a paginated list of expenses belonging to a business."""

    filters = [Expense.business_id == business_id]

    if category is not None:
        filters.append(Expense.category == category)

    if start_date is not None:
        filters.append(Expense.expense_date >= start_date)

    if end_date is not None:
        filters.append(Expense.expense_date <= end_date)

    total = db.scalar(
        select(func.count(Expense.id)).where(*filters)
    ) or 0

    statement = (
        select(Expense)
        .where(*filters)
        .order_by(
            Expense.expense_date.desc(),
            Expense.created_at.desc(),
            Expense.id.desc(),
        )
        .offset(get_offset(page, page_size))
        .limit(page_size)
    )

    expenses = list(db.scalars(statement).all())

    return expenses, total


def get_expense_by_id(
    db: Session,
    business_id: UUID,
    expense_id: UUID,
) -> Expense | None:
    """Retrieve an expense within a specific business."""

    statement = select(Expense).where(
        Expense.id == expense_id,
        Expense.business_id == business_id,
    )

    return db.scalar(statement)


def get_expense_by_id_for_update(
    db: Session,
    business_id: UUID,
    expense_id: UUID,
) -> Expense | None:
    """Retrieve and lock an expense belonging to a business."""

    statement = (
        select(Expense)
        .where(
            Expense.id == expense_id,
            Expense.business_id == business_id,
        )
        .with_for_update()
    )

    return db.scalar(statement)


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
    """Create an expense for a specific business."""

    expense = Expense(
        business_id=business_id,
        category=category,
        description=description,
        amount=amount,
        expense_date=expense_date,
        payment_method=payment_method,
        created_by=created_by,
    )

    db.add(expense)
    db.flush()

    return expense


def update_expense(
    db: Session,
    expense: Expense,
    update_data: dict,
) -> Expense:
    """Update the supplied expense fields."""

    for field, value in update_data.items():
        setattr(expense, field, value)

    db.flush()

    return expense


def delete_expense(
    db: Session,
    expense: Expense,
) -> None:
    """Delete an expense."""

    db.delete(expense)
    db.flush()
