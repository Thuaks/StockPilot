
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.sale import (
    PaymentCreate,
    SaleCreate,
    SaleUpdate,
)


def valid_sale_data():
    return {
        "sale_number": "SALE-001",
        "items": [
            {
                "product_id": uuid4(),
                "quantity": "5.000",
            }
        ],
    }


def test_sale_create_valid_data():
    sale = SaleCreate(
        sale_number=" SALE-001 ",
        customer_id=uuid4(),
        sale_source="POS",
        items=[
            {
                "product_id": uuid4(),
                "quantity": "5.000",
            }
        ],
    )

    assert sale.sale_number == "SALE-001"
    assert sale.sale_source == "POS"
    assert sale.discount_amount == Decimal("0.00")
    assert sale.tax_amount == Decimal("0.00")
    assert len(sale.items) == 1


def test_sale_create_defaults_to_manual_source():
    sale = SaleCreate(**valid_sale_data())

    assert sale.sale_source == "MANUAL"


def test_sale_create_allows_multiple_items():
    sale = SaleCreate(
        sale_number="SALE-002",
        items=[
            {
                "product_id": uuid4(),
                "quantity": "2",
            },
            {
                "product_id": uuid4(),
                "quantity": "3",
            },
        ],
    )

    assert len(sale.items) == 2


def test_sale_create_rejects_empty_items():
    with pytest.raises(ValidationError):
        SaleCreate(
            sale_number="SALE-001",
            items=[],
        )


def test_sale_create_rejects_duplicate_products():
    product_id = uuid4()

    with pytest.raises(ValidationError):
        SaleCreate(
            sale_number="SALE-001",
            items=[
                {
                    "product_id": product_id,
                    "quantity": "5",
                },
                {
                    "product_id": product_id,
                    "quantity": "3",
                },
            ],
        )


@pytest.mark.parametrize(
    "quantity",
    ["0", "-1"],
)
def test_sale_create_rejects_invalid_quantity(quantity):
    with pytest.raises(ValidationError):
        SaleCreate(
            sale_number="SALE-001",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": quantity,
                }
            ],
        )


def test_sale_create_rejects_negative_discount():
    with pytest.raises(ValidationError):
        SaleCreate(
            sale_number="SALE-001",
            discount_amount="-10",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": "2",
                }
            ],
        )


def test_sale_create_rejects_negative_item_tax():
    with pytest.raises(ValidationError):
        SaleCreate(
            sale_number="SALE-001",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": "2",
                    "tax_amount": "-10",
                }
            ],
        )


def test_sale_create_rejects_blank_sale_number():
    with pytest.raises(ValidationError):
        SaleCreate(
            sale_number="   ",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": "2",
                }
            ],
        )


def test_sale_create_rejects_invalid_sale_source():
    with pytest.raises(ValidationError):
        SaleCreate(
            sale_number="SALE-001",
            sale_source="ONLINE",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": "2",
                }
            ],
        )


def test_sale_update_valid_data():
    sale = SaleUpdate(
        discount_amount="50.00",
        tax_amount="20.00",
    )

    assert sale.discount_amount == Decimal("50.00")
    assert sale.tax_amount == Decimal("20.00")


def test_sale_update_rejects_empty_update():
    with pytest.raises(ValidationError):
        SaleUpdate()


def test_sale_update_rejects_null_sale_source():
    with pytest.raises(ValidationError):
        SaleUpdate(sale_source=None)


def test_sale_update_rejects_null_discount():
    with pytest.raises(ValidationError):
        SaleUpdate(discount_amount=None)


def test_sale_update_rejects_duplicate_products():
    product_id = uuid4()

    with pytest.raises(ValidationError):
        SaleUpdate(
            items=[
                {
                    "product_id": product_id,
                    "quantity": "5",
                },
                {
                    "product_id": product_id,
                    "quantity": "3",
                },
            ]
        )


def test_sale_update_rejects_empty_items():
    with pytest.raises(ValidationError):
        SaleUpdate(items=[])


def test_payment_create_valid_data():
    payment = PaymentCreate(
        amount="2000.00",
        payment_method="M-Pesa",
        transaction_reference=" MPESA-123 ",
    )

    assert payment.amount == Decimal("2000.00")
    assert payment.payment_method == "M-Pesa"
    assert payment.transaction_reference == "MPESA-123"


def test_payment_create_allows_supported_payment_methods():
    for method in ["Cash", "M-Pesa", "Card", "Bank"]:
        payment = PaymentCreate(
            amount="100.00",
            payment_method=method,
        )

        assert payment.payment_method == method


@pytest.mark.parametrize(
    "amount",
    ["0", "-100"],
)
def test_payment_create_rejects_invalid_amount(amount):
    with pytest.raises(ValidationError):
        PaymentCreate(
            amount=amount,
            payment_method="Cash",
        )


def test_payment_create_rejects_invalid_payment_method():
    with pytest.raises(ValidationError):
        PaymentCreate(
            amount="100.00",
            payment_method="Bitcoin",
        )


def test_payment_create_blank_reference_becomes_none():
    payment = PaymentCreate(
        amount="100.00",
        payment_method="Cash",
        transaction_reference="   ",
    )

    assert payment.transaction_reference is None


def test_payment_create_allows_missing_reference():
    payment = PaymentCreate(
        amount="100.00",
        payment_method="Cash",
    )

    assert payment.transaction_reference is None
