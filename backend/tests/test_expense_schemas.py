
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.expense import (
    ExpenseCreate,
    ExpenseResponse,
    ExpenseUpdate,
)


def test_expense_create_valid_data():
    expense = ExpenseCreate(
        category=" Rent ",
        description=" December office rent ",
        amount="15000.00",
        expense_date=date(2026, 12, 1),
        payment_method="M-Pesa",
    )

    assert expense.category == "Rent"
    assert expense.description == "December office rent"
    assert expense.amount == Decimal("15000.00")
    assert expense.payment_method == "M-Pesa"


def test_expense_create_allows_optional_description():
    expense = ExpenseCreate(
        category="Transport",
        amount="500.00",
        expense_date=date(2026, 12, 10),
        payment_method="Cash",
    )

    assert expense.description is None


def test_expense_create_blank_description_becomes_none():
    expense = ExpenseCreate(
        category="Transport",
        description="   ",
        amount="500.00",
        expense_date=date(2026, 12, 10),
        payment_method="Cash",
    )

    assert expense.description is None


def test_expense_create_rejects_blank_category():
    with pytest.raises(ValidationError):
        ExpenseCreate(
            category="   ",
            amount="500.00",
            expense_date=date(2026, 12, 10),
            payment_method="Cash",
        )


@pytest.mark.parametrize(
    "amount",
    ["0", "-1", "-100.50"],
)
def test_expense_create_rejects_non_positive_amount(amount):
    with pytest.raises(ValidationError):
        ExpenseCreate(
            category="Transport",
            amount=amount,
            expense_date=date(2026, 12, 10),
            payment_method="Cash",
        )


def test_expense_create_rejects_amount_with_excess_decimal_places():
    with pytest.raises(ValidationError):
        ExpenseCreate(
            category="Transport",
            amount="100.123",
            expense_date=date(2026, 12, 10),
            payment_method="Cash",
        )


@pytest.mark.parametrize(
    "payment_method",
    ["Cash", "M-Pesa", "Card", "Bank"],
)
def test_expense_create_accepts_valid_payment_methods(payment_method):
    expense = ExpenseCreate(
        category="Supplies",
        amount="1000.00",
        expense_date=date(2026, 12, 10),
        payment_method=payment_method,
    )

    assert expense.payment_method == payment_method


@pytest.mark.parametrize(
    "payment_method",
    ["Mpesa", "Cheque", "Crypto", "cash", ""],
)
def test_expense_create_rejects_invalid_payment_methods(payment_method):
    with pytest.raises(ValidationError):
        ExpenseCreate(
            category="Supplies",
            amount="1000.00",
            expense_date=date(2026, 12, 10),
            payment_method=payment_method,
        )


def test_expense_create_rejects_missing_required_fields():
    with pytest.raises(ValidationError):
        ExpenseCreate(
            category="Transport",
        )


def test_expense_update_valid_data():
    expense = ExpenseUpdate(
        amount="2500.00",
        payment_method="Bank",
    )

    assert expense.amount == Decimal("2500.00")
    assert expense.payment_method == "Bank"


def test_expense_update_allows_clearing_description():
    expense = ExpenseUpdate(
        description=None,
    )

    assert expense.description is None


def test_expense_update_blank_description_becomes_none():
    expense = ExpenseUpdate(
        description="   ",
    )

    assert expense.description is None


def test_expense_update_trims_category():
    expense = ExpenseUpdate(
        category=" Electricity ",
    )

    assert expense.category == "Electricity"


def test_expense_update_rejects_empty_update():
    with pytest.raises(ValidationError):
        ExpenseUpdate()


@pytest.mark.parametrize(
    "field",
    [
        "category",
        "amount",
        "expense_date",
        "payment_method",
    ],
)
def test_expense_update_rejects_null_required_fields(field):
    with pytest.raises(ValidationError):
        ExpenseUpdate(**{field: None})


def test_expense_update_rejects_non_positive_amount():
    with pytest.raises(ValidationError):
        ExpenseUpdate(amount="0")


def test_expense_update_rejects_invalid_payment_method():
    with pytest.raises(ValidationError):
        ExpenseUpdate(payment_method="Cheque")


def test_expense_update_rejects_blank_category():
    with pytest.raises(ValidationError):
        ExpenseUpdate(category="   ")


def test_expense_response_valid_data():
    expense_id = uuid4()
    business_id = uuid4()
    user_id = uuid4()

    expense = ExpenseResponse(
        id=expense_id,
        business_id=business_id,
        category="Rent",
        description="Office rent",
        amount="15000.00",
        expense_date=date(2026, 12, 1),
        payment_method="M-Pesa",
        created_by=user_id,
        created_at="2026-12-01T10:00:00Z",
        updated_at="2026-12-01T10:00:00Z",
    )

    assert expense.id == expense_id
    assert expense.business_id == business_id
    assert expense.created_by == user_id
    assert expense.amount == Decimal("15000.00")
    assert expense.expense_date == date(2026, 12, 1)
