
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.purchase import (
    PurchaseCreate,
    PurchaseReceiveRequest,
    PurchaseUpdate,
)


def test_purchase_create_valid_data():
    product_id = uuid4()

    purchase = PurchaseCreate(
        supplier_id=uuid4(),
        purchase_number=" PO-001 ",
        items=[
            {
                "product_id": product_id,
                "quantity": "10.000",
                "unit_cost": "150.00",
            }
        ],
    )

    assert purchase.purchase_number == "PO-001"
    assert purchase.tax_amount == Decimal("0.00")
    assert len(purchase.items) == 1


def test_purchase_create_rejects_empty_items():
    with pytest.raises(ValidationError):
        PurchaseCreate(
            supplier_id=uuid4(),
            purchase_number="PO-001",
            items=[],
        )


def test_purchase_create_rejects_duplicate_products():
    product_id = uuid4()

    with pytest.raises(ValidationError):
        PurchaseCreate(
            supplier_id=uuid4(),
            purchase_number="PO-001",
            items=[
                {
                    "product_id": product_id,
                    "quantity": "10",
                    "unit_cost": "100",
                },
                {
                    "product_id": product_id,
                    "quantity": "5",
                    "unit_cost": "100",
                },
            ],
        )


@pytest.mark.parametrize(
    "quantity",
    ["0", "-1"],
)
def test_purchase_create_rejects_invalid_quantity(quantity):
    with pytest.raises(ValidationError):
        PurchaseCreate(
            supplier_id=uuid4(),
            purchase_number="PO-001",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": quantity,
                    "unit_cost": "100",
                }
            ],
        )


def test_purchase_create_rejects_negative_tax():
    with pytest.raises(ValidationError):
        PurchaseCreate(
            supplier_id=uuid4(),
            purchase_number="PO-001",
            tax_amount="-10",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": "5",
                    "unit_cost": "100",
                }
            ],
        )


def test_purchase_create_rejects_blank_purchase_number():
    with pytest.raises(ValidationError):
        PurchaseCreate(
            supplier_id=uuid4(),
            purchase_number="   ",
            items=[
                {
                    "product_id": uuid4(),
                    "quantity": "5",
                    "unit_cost": "100",
                }
            ],
        )


def test_purchase_update_valid_data():
    purchase = PurchaseUpdate(
        tax_amount="50.00",
    )

    assert purchase.tax_amount == Decimal("50.00")


def test_purchase_update_rejects_empty_update():
    with pytest.raises(ValidationError):
        PurchaseUpdate()


def test_purchase_update_rejects_null_supplier():
    with pytest.raises(ValidationError):
        PurchaseUpdate(supplier_id=None)


def test_purchase_update_rejects_duplicate_products():
    product_id = uuid4()

    with pytest.raises(ValidationError):
        PurchaseUpdate(
            items=[
                {
                    "product_id": product_id,
                    "quantity": "10",
                    "unit_cost": "100",
                },
                {
                    "product_id": product_id,
                    "quantity": "5",
                    "unit_cost": "100",
                },
            ]
        )


def test_purchase_receive_valid_data():
    item_id = uuid4()

    receipt = PurchaseReceiveRequest(
        items=[
            {
                "purchase_item_id": item_id,
                "quantity_received": "5.000",
                "unit_cost": "120.00",
            }
        ],
        notes="First delivery",
    )

    assert receipt.items[0].quantity_received == Decimal("5.000")
    assert receipt.notes == "First delivery"


def test_purchase_receive_rejects_duplicate_items():
    item_id = uuid4()

    with pytest.raises(ValidationError):
        PurchaseReceiveRequest(
            items=[
                {
                    "purchase_item_id": item_id,
                    "quantity_received": "5",
                },
                {
                    "purchase_item_id": item_id,
                    "quantity_received": "3",
                },
            ]
        )


def test_purchase_receive_rejects_zero_quantity():
    with pytest.raises(ValidationError):
        PurchaseReceiveRequest(
            items=[
                {
                    "purchase_item_id": uuid4(),
                    "quantity_received": "0",
                }
            ]
        )


def test_purchase_receive_rejects_negative_unit_cost():
    with pytest.raises(ValidationError):
        PurchaseReceiveRequest(
            items=[
                {
                    "purchase_item_id": uuid4(),
                    "quantity_received": "5",
                    "unit_cost": "-10",
                }
            ]
        )


def test_purchase_receive_blank_notes_become_none():
    receipt = PurchaseReceiveRequest(
        items=[
            {
                "purchase_item_id": uuid4(),
                "quantity_received": "5",
            }
        ],
        notes="   ",
    )

    assert receipt.notes is None
