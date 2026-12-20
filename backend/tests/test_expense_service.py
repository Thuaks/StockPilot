
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.models.business import Business
from app.models.expense import Expense
from app.models.user import User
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
    create_user,
    expense_data,
):
    business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
        **expense_data(),
    )

    assert expense.id is not None
    assert expense.business_id == business.id
    assert expense.created_by == user.id
    assert expense.category == "Rent"
    assert expense.description == "December office rent"
    assert expense.amount == Decimal("15000.00")
    assert expense.expense_date == date(2026, 12, 1)
    assert expense.payment_method == "M-Pesa"


def test_create_expense_without_optional_description(
    db_session,
    create_business,
    create_user,
):
    business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        category="Transport",
        amount=Decimal("500.00"),
        expense_date=date(2026, 12, 10),
        payment_method="Cash",
        created_by=user.id,
    )

    assert expense.category == "Transport"
    assert expense.description is None


def test_get_expense_successfully(
    db_session,
    create_business,
    create_user,
    expense_data,
):
    business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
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
    create_user,
    expense_data,
):
    business = create_business()
    another_business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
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
    create_user,
):
    business = create_business()
    another_business = create_business()
    user = create_user()

    first_expense = create_expense(
        db_session,
        business.id,
        "Rent",
        Decimal("15000.00"),
        date(2026, 12, 1),
        "M-Pesa",
        user.id,
    )

    second_expense = create_expense(
        db_session,
        business.id,
        "Transport",
        Decimal("500.00"),
        date(2026, 12, 10),
        "Cash",
        user.id,
    )

    create_expense(
        db_session,
        another_business.id,
        "Supplies",
        Decimal("2000.00"),
        date(2026, 12, 5),
        "Bank",
        user.id,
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
    create_user,
):
    business = create_business()
    user = create_user()

    rent = create_expense(
        db_session,
        business.id,
        "Rent",
        Decimal("15000.00"),
        date(2026, 12, 1),
        "M-Pesa",
        user.id,
    )

    create_expense(
        db_session,
        business.id,
        "Transport",
        Decimal("500.00"),
        date(2026, 12, 10),
        "Cash",
        user.id,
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
    create_user,
):
    business = create_business()
    user = create_user()

    create_expense(
        db_session,
        business.id,
        "Rent",
        Decimal("15000.00"),
        date(2026, 12, 1),
        "M-Pesa",
        user.id,
    )

    included_expense = create_expense(
        db_session,
        business.id,
        "Transport",
        Decimal("500.00"),
        date(2026, 12, 10),
        "Cash",
        user.id,
    )

    create_expense(
        db_session,
        business.id,
        "Supplies",
        Decimal("2000.00"),
        date(2026, 12, 20),
        "Bank",
        user.id,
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
    create_user,
):
    business = create_business()
    user = create_user()

    for day in range(1, 4):
        create_expense(
            db_session,
            business.id,
            "Transport",
            Decimal("500.00"),
            date(2026, 12, day),
            "Cash",
            user.id,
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
    create_user,
    expense_data,
):
    business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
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
    )

    assert updated_expense.category == "Utilities"
    assert updated_expense.amount == Decimal("2500.00")
    assert updated_expense.payment_method == "Bank"
    assert updated_expense.description == "December office rent"


def test_update_expense_can_clear_description(
    db_session,
    create_business,
    create_user,
    expense_data,
):
    business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
        **expense_data(),
    )

    updated_expense = update_expense(
        db_session,
        business.id,
        expense.id,
        {"description": None},
    )

    assert updated_expense.description is None


def test_update_expense_rejects_expense_from_another_business(
    db_session,
    create_business,
    create_user,
    expense_data,
):
    business = create_business()
    another_business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
        **expense_data(),
    )

    with pytest.raises(ExpenseNotFoundError):
        update_expense(
            db_session,
            another_business.id,
            expense.id,
            {"category": "Unauthorized Update"},
        )


def test_delete_expense_successfully(
    db_session,
    create_business,
    create_user,
    expense_data,
):
    business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
        **expense_data(),
    )

    delete_expense(
        db_session,
        business.id,
        expense.id,
    )

    assert db_session.get(Expense, expense.id) is None


def test_delete_expense_rejects_expense_from_another_business(
    db_session,
    create_business,
    create_user,
    expense_data,
):
    business = create_business()
    another_business = create_business()
    user = create_user()

    expense = create_expense(
        db_session,
        business.id,
        created_by=user.id,
        **expense_data(),
    )

    with pytest.raises(ExpenseNotFoundError):
        delete_expense(
            db_session,
            another_business.id,
            expense.id,
        )

    assert db_session.get(Expense, expense.id) is not None
