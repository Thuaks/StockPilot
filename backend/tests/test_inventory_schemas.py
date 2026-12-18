
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.inventory import (
    StockAdjustmentRequest,
    StockInRequest,
    StockOutRequest,
)


def test_stock_in_accepts_valid_data():
    request = StockInRequest(
        product_id=uuid4(),
        quantity="10.500",
        unit_cost="250.00",
        notes="Initial stock",
    )

    assert request.quantity == Decimal("10.500")
    assert request.unit_cost == Decimal("250.00")


def test_stock_in_rejects_zero_quantity():
    with pytest.raises(ValidationError):
        StockInRequest(
            product_id=uuid4(),
            quantity="0",
            unit_cost="250.00",
        )


def test_stock_in_rejects_negative_quantity():
    with pytest.raises(ValidationError):
        StockInRequest(
            product_id=uuid4(),
            quantity="-5",
            unit_cost="250.00",
        )


def test_stock_in_rejects_negative_unit_cost():
    with pytest.raises(ValidationError):
        StockInRequest(
            product_id=uuid4(),
            quantity="5",
            unit_cost="-10",
        )


def test_stock_out_accepts_valid_data():
    request = StockOutRequest(
        product_id=uuid4(),
        quantity="3.000",
        notes="Customer sale",
    )

    assert request.quantity == Decimal("3.000")


def test_stock_out_rejects_zero_quantity():
    with pytest.raises(ValidationError):
        StockOutRequest(
            product_id=uuid4(),
            quantity="0",
        )


def test_adjustment_accepts_increase():
    request = StockAdjustmentRequest(
        product_id=uuid4(),
        adjustment_type="INCREASE",
        quantity="5",
        unit_cost="100",
        notes="Physical count correction",
    )

    assert request.adjustment_type == "INCREASE"


def test_adjustment_accepts_lowercase_type():
    request = StockAdjustmentRequest(
        product_id=uuid4(),
        adjustment_type="increase",
        quantity="5",
        notes="Physical count correction",
    )

    assert request.adjustment_type == "INCREASE"


def test_adjustment_rejects_invalid_type():
    with pytest.raises(ValidationError):
        StockAdjustmentRequest(
            product_id=uuid4(),
            adjustment_type="REMOVE",
            quantity="5",
            notes="Physical count correction",
        )


def test_adjustment_requires_notes():
    with pytest.raises(ValidationError):
        StockAdjustmentRequest(
            product_id=uuid4(),
            adjustment_type="DECREASE",
            quantity="5",
            notes="   ",
        )


def test_adjustment_rejects_zero_quantity():
    with pytest.raises(ValidationError):
        StockAdjustmentRequest(
            product_id=uuid4(),
            adjustment_type="DECREASE",
            quantity="0",
            notes="Physical count correction",
        )
