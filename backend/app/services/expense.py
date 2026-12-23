
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.expense import Expense
from app.repositories import expense as expense_repository
from app.schemas.expense import ExpenseResponse
from app.schemas.pagination import PaginatedResponse
from app.services.audit import create_audit_log


class ExpenseNotFoundError(Exception):
    """Raised when an expense does not exist in a business."""


def _expense_audit_snapshot(expense: Expense) -> dict[str, Any]:
    """Return a JSON-safe snapshot of an expense."""

    return {
        "category": expense.category,
        "description": expense.description,
        "amount": str(expense.amount),
        "expense_date": expense.expense_date.isoformat(),
        "payment_method": expense.payment_method,
        "created_by": str(expense.created_by),
    }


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
    ip_address: str | None = None,
) -> Expense:
    """Create an expense and record its audit event."""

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

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=created_by,
            action="EXPENSE_CREATED",
            entity_type="Expense",
            entity_id=expense.id,
            details=_expense_audit_snapshot(expense),
            ip_address=ip_address,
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
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Expense:
    """Update an expense and record its audit event."""

    try:
        expense = expense_repository.get_expense_by_id_for_update(
            db,
            business_id,
            expense_id,
        )

        if expense is None:
            raise ExpenseNotFoundError("Expense not found.")

        before = _expense_audit_snapshot(expense)

        expense = expense_repository.update_expense(
            db,
            expense,
            update_data,
        )

        after = _expense_audit_snapshot(expense)

        if before != after:
            create_audit_log(
                db=db,
                business_id=business_id,
                user_id=actor_user_id,
                action="EXPENSE_UPDATED",
                entity_type="Expense",
                entity_id=expense.id,
                details={
                    "before": before,
                    "after": after,
                },
                ip_address=ip_address,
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
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> None:
    """Delete an expense and preserve its details in the audit log."""

    try:
        expense = expense_repository.get_expense_by_id_for_update(
            db,
            business_id,
            expense_id,
        )

        if expense is None:
            raise ExpenseNotFoundError("Expense not found.")

        snapshot = _expense_audit_snapshot(expense)

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=actor_user_id,
            action="EXPENSE_DELETED",
            entity_type="Expense",
            entity_id=expense.id,
            details=snapshot,
            ip_address=ip_address,
        )

        expense_repository.delete_expense(
            db,
            expense,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
