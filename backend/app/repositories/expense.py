
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.expense import Expense


def get_expenses(
    db: Session,
    business_id: UUID,
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[Expense]:
    """Retrieve expenses belonging to a business with optional filters."""

    statement = select(Expense).where(
        Expense.business_id == business_id,
    )

    if category is not None:
        statement = statement.where(
            Expense.category == category,
        )

    if start_date is not None:
        statement = statement.where(
            Expense.expense_date >= start_date,
        )

    if end_date is not None:
        statement = statement.where(
            Expense.expense_date <= end_date,
        )

    statement = (
        statement
        .order_by(
            Expense.expense_date.desc(),
            Expense.created_at.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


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
