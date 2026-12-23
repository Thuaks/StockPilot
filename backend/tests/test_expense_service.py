
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.expense import Expense
from app.models.user import User
from app.services import expense as expense_service
from app.services.expense import (
    ExpenseNotFoundError,
    create_expense,
    delete_expense,
    get_expense,
    get_expenses,
    update_expense,
)


@pytest.fixture
def create_business(db_session):
    """Create a test business."""

    def _create_business():
        business = Business(
            name=f"Test Business {uuid.uuid4()}",
            business_type="Retail",
            country="Kenya",
            currency="KES",
            is_active=True,
        )

        db_session.add(business)
        db_session.flush()

        return business

    return _create_business


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Test User",
            email=f"{uuid.uuid4()}@example.com",
            password_hash="test-password-hash",
            is_active=True,
        )

        db_session.add(user)
        db_session.flush()

        return user

    return _create_user


@pytest.fixture
def actor_user(create_user):
    """Provide a user who performs expense operations."""

    return create_user()


@pytest.fixture
def expense_data():
    """Provide valid expense creation data."""

    def _expense_data(**overrides):
        data = {
            "category": "Rent",
            "description": "December office rent",
            "amount": Decimal("15000.00"),
            "expense_date": date(2026, 12, 1),
            "payment_method": "M-Pesa",
        }

        data.update(overrides)

        return data

    return _expense_data


def test_create_expense_successfully(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    assert expense.id is not None
    assert expense.business_id == business.id
    assert expense.created_by == actor_user.id
    assert expense.category == "Rent"
    assert expense.description == "December office rent"
    assert expense.amount == Decimal("15000.00")
    assert expense.expense_date == date(2026, 12, 1)
    assert expense.payment_method == "M-Pesa"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="EXPENSE_CREATED",
            entity_type="Expense",
            entity_id=expense.id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details == {
        "category": "Rent",
        "description": "December office rent",
        "amount": "15000.00",
        "expense_date": "2026-12-01",
        "payment_method": "M-Pesa",
        "created_by": str(actor_user.id),
    }


def test_create_expense_without_optional_description(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        category="Transport",
        amount=Decimal("500.00"),
        expense_date=date(2026, 12, 10),
        payment_method="Cash",
        created_by=actor_user.id,
    )

    assert expense.category == "Transport"
    assert expense.description is None

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="EXPENSE_CREATED",
            entity_type="Expense",
            entity_id=expense.id,
        )
        .one()
    )

    assert audit_log.details["description"] is None


def test_get_expense_successfully(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    retrieved_expense = get_expense(
        db_session,
        business.id,
        expense.id,
    )

    assert retrieved_expense.id == expense.id
    assert retrieved_expense.category == expense.category


def test_get_expense_rejects_nonexistent_expense(
    db_session,
    create_business,
):
    business = create_business()

    with pytest.raises(ExpenseNotFoundError):
        get_expense(
            db_session,
            business.id,
            uuid.uuid4(),
        )


def test_expense_cannot_be_accessed_from_another_business(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()
    another_business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    with pytest.raises(ExpenseNotFoundError):
        get_expense(
            db_session,
            another_business.id,
            expense.id,
        )


def test_get_expenses_returns_only_business_expenses(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()
    another_business = create_business()

    first_expense = create_expense(
        db_session,
        business.id,
        "Rent",
        Decimal("15000.00"),
        date(2026, 12, 1),
        "M-Pesa",
        actor_user.id,
    )

    second_expense = create_expense(
        db_session,
        business.id,
        "Transport",
        Decimal("500.00"),
        date(2026, 12, 10),
        "Cash",
        actor_user.id,
    )

    create_expense(
        db_session,
        another_business.id,
        "Supplies",
        Decimal("2000.00"),
        date(2026, 12, 5),
        "Bank",
        actor_user.id,
    )

    expenses = get_expenses(
        db_session,
        business.id,
    )

    expense_ids = {
        expense.id for expense in expenses.items
    }

    assert expense_ids == {
        first_expense.id,
        second_expense.id,
    }


def test_get_expenses_returns_empty_list_for_business_without_expenses(
    db_session,
    create_business,
):
    business = create_business()

    expenses = get_expenses(
        db_session,
        business.id,
    )

    assert expenses.items == []


def test_get_expenses_filters_by_category(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()

    rent = create_expense(
        db_session,
        business.id,
        "Rent",
        Decimal("15000.00"),
        date(2026, 12, 1),
        "M-Pesa",
        actor_user.id,
    )

    create_expense(
        db_session,
        business.id,
        "Transport",
        Decimal("500.00"),
        date(2026, 12, 10),
        "Cash",
        actor_user.id,
    )

    expenses = get_expenses(
        db_session,
        business.id,
        category="Rent",
    )

    assert len(expenses.items) == 1
    assert expenses.items[0].id == rent.id


def test_get_expenses_filters_by_date_range(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()

    create_expense(
        db_session,
        business.id,
        "Rent",
        Decimal("15000.00"),
        date(2026, 12, 1),
        "M-Pesa",
        actor_user.id,
    )

    included_expense = create_expense(
        db_session,
        business.id,
        "Transport",
        Decimal("500.00"),
        date(2026, 12, 10),
        "Cash",
        actor_user.id,
    )

    create_expense(
        db_session,
        business.id,
        "Supplies",
        Decimal("2000.00"),
        date(2026, 12, 20),
        "Bank",
        actor_user.id,
    )

    expenses = get_expenses(
        db_session,
        business.id,
        start_date=date(2026, 12, 5),
        end_date=date(2026, 12, 15),
    )

    assert len(expenses.items) == 1
    assert expenses.items[0].id == included_expense.id


def test_get_expenses_applies_pagination(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()

    for day in range(1, 4):
        create_expense(
            db_session,
            business.id,
            "Transport",
            Decimal("500.00"),
            date(2026, 12, day),
            "Cash",
            actor_user.id,
        )

    expenses = get_expenses(
        db_session,
        business.id,
        page=2,
        page_size=1,
    )

    assert len(expenses.items) == 1
    assert expenses.items[0].expense_date == date(2026, 12, 2)


def test_update_expense_successfully(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    updated_expense = update_expense(
        db_session,
        business.id,
        expense.id,
        {
            "category": "Utilities",
            "amount": Decimal("2500.00"),
            "payment_method": "Bank",
        },
        actor_user_id=actor_user.id,
    )

    assert updated_expense.category == "Utilities"
    assert updated_expense.amount == Decimal("2500.00")
    assert updated_expense.payment_method == "Bank"
    assert updated_expense.description == "December office rent"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="EXPENSE_UPDATED",
            entity_type="Expense",
            entity_id=expense.id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["before"] == {
        "category": "Rent",
        "description": "December office rent",
        "amount": "15000.00",
        "expense_date": "2026-12-01",
        "payment_method": "M-Pesa",
        "created_by": str(actor_user.id),
    }
    assert audit_log.details["after"] == {
        "category": "Utilities",
        "description": "December office rent",
        "amount": "2500.00",
        "expense_date": "2026-12-01",
        "payment_method": "Bank",
        "created_by": str(actor_user.id),
    }


def test_update_expense_can_clear_description(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    updated_expense = update_expense(
        db_session,
        business.id,
        expense.id,
        {"description": None},
        actor_user_id=actor_user.id,
    )

    assert updated_expense.description is None


def test_update_expense_without_changes_does_not_create_audit_log(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    initial_count = (
        db_session.query(AuditLog)
        .filter_by(
            action="EXPENSE_UPDATED",
            entity_id=expense.id,
        )
        .count()
    )

    update_expense(
        db_session,
        business.id,
        expense.id,
        {"category": "Rent"},
        actor_user_id=actor_user.id,
    )

    final_count = (
        db_session.query(AuditLog)
        .filter_by(
            action="EXPENSE_UPDATED",
            entity_id=expense.id,
        )
        .count()
    )

    assert initial_count == 0
    assert final_count == 0


def test_update_expense_rejects_expense_from_another_business(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()
    another_business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    with pytest.raises(ExpenseNotFoundError):
        update_expense(
            db_session,
            another_business.id,
            expense.id,
            {"category": "Unauthorized Update"},
            actor_user_id=actor_user.id,
        )


def test_delete_expense_successfully(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    expense_id = expense.id

    delete_expense(
        db_session,
        business.id,
        expense_id,
        actor_user_id=actor_user.id,
    )

    assert db_session.get(Expense, expense_id) is None

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="EXPENSE_DELETED",
            entity_type="Expense",
            entity_id=expense_id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details == {
        "category": "Rent",
        "description": "December office rent",
        "amount": "15000.00",
        "expense_date": "2026-12-01",
        "payment_method": "M-Pesa",
        "created_by": str(actor_user.id),
    }


def test_delete_expense_rejects_expense_from_another_business(
    db_session,
    create_business,
    actor_user,
    expense_data,
):
    business = create_business()
    another_business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    with pytest.raises(ExpenseNotFoundError):
        delete_expense(
            db_session,
            another_business.id,
            expense.id,
            actor_user_id=actor_user.id,
        )

    assert db_session.get(Expense, expense.id) is not None

def test_create_expense_rolls_back_when_audit_logging_fails(
    db_session,
    create_business,
    actor_user,
    expense_data,
    monkeypatch,
):
    business = create_business()

    original_create_audit_log = expense_service.create_audit_log

    def create_audit_log_with_invalid_user(**kwargs):
        kwargs["user_id"] = uuid.uuid4()
        return original_create_audit_log(**kwargs)

    monkeypatch.setattr(
        expense_service,
        "create_audit_log",
        create_audit_log_with_invalid_user,
    )

    with pytest.raises(Exception):
        create_expense(
            db_session,
            business.id,
            created_by=actor_user.id,
            **expense_data(),
        )

    assert (
        db_session.query(Expense)
        .filter_by(business_id=business.id)
        .count()
        == 0
    )

    assert (
        db_session.query(AuditLog)
        .filter_by(
            business_id=business.id,
            action="EXPENSE_CREATED",
        )
        .count()
        == 0
    )


def test_update_expense_rolls_back_when_audit_logging_fails(
    db_session,
    create_business,
    actor_user,
    expense_data,
    monkeypatch,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    expense_id = expense.id
    original_create_audit_log = expense_service.create_audit_log

    def create_audit_log_with_invalid_user(**kwargs):
        kwargs["user_id"] = uuid.uuid4()
        return original_create_audit_log(**kwargs)

    monkeypatch.setattr(
        expense_service,
        "create_audit_log",
        create_audit_log_with_invalid_user,
    )

    with pytest.raises(Exception):
        update_expense(
            db_session,
            business.id,
            expense_id,
            {"category": "Utilities"},
            actor_user_id=actor_user.id,
        )

    db_session.expire_all()

    persisted_expense = db_session.get(Expense, expense_id)

    assert persisted_expense is not None
    assert persisted_expense.category == "Rent"

    assert (
        db_session.query(AuditLog)
        .filter_by(
            entity_id=expense_id,
            action="EXPENSE_UPDATED",
        )
        .count()
        == 0
    )


def test_delete_expense_rolls_back_when_deletion_fails(
    db_session,
    create_business,
    actor_user,
    expense_data,
    monkeypatch,
):
    business = create_business()

    expense = create_expense(
        db_session,
        business.id,
        created_by=actor_user.id,
        **expense_data(),
    )

    expense_id = expense.id
    original_delete_expense = expense_service.expense_repository.delete_expense

    def delete_expense_then_fail(db, expense):
        original_delete_expense(db, expense)
        raise RuntimeError("Simulated deletion failure.")

    monkeypatch.setattr(
        expense_service.expense_repository,
        "delete_expense",
        delete_expense_then_fail,
    )

    with pytest.raises(RuntimeError, match="Simulated deletion failure"):
        delete_expense(
            db_session,
            business.id,
            expense_id,
            actor_user_id=actor_user.id,
        )

    db_session.expire_all()

    persisted_expense = db_session.get(Expense, expense_id)

    assert persisted_expense is not None

    assert (
        db_session.query(AuditLog)
        .filter_by(
            entity_id=expense_id,
            action="EXPENSE_DELETED",
        )
        .count()
        == 0
    )
