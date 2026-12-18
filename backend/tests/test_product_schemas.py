
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.product import ProductCreate, ProductUpdate


def test_valid_product_creation():
    product = ProductCreate(
        name="Wireless Mouse",
        sku="WM-001",
        cost_price=Decimal("500.00"),
        selling_price=Decimal("850.00"),
    )

    assert product.name == "Wireless Mouse"
    assert product.sku == "WM-001"
    assert product.cost_price == Decimal("500.00")
    assert product.selling_price == Decimal("850.00")
    assert product.unit_of_measure == "piece"
    assert product.reorder_level == Decimal("0.000")
    assert product.is_active is True


def test_product_strings_are_trimmed():
    product = ProductCreate(
        name="  Wireless Mouse  ",
        sku="  WM-001  ",
        unit_of_measure="  piece  ",
        description="  Computer accessory  ",
        cost_price=Decimal("500.00"),
        selling_price=Decimal("850.00"),
    )

    assert product.name == "Wireless Mouse"
    assert product.sku == "WM-001"
    assert product.unit_of_measure == "piece"
    assert product.description == "Computer accessory"


@pytest.mark.parametrize(
    "field",
    ["name", "sku", "unit_of_measure"],
)
def test_product_creation_rejects_empty_required_strings(field):
    data = {
        "name": "Wireless Mouse",
        "sku": "WM-001",
        "cost_price": Decimal("500.00"),
        "selling_price": Decimal("850.00"),
    }

    data[field] = "   "

    with pytest.raises(ValidationError):
        ProductCreate(**data)


@pytest.mark.parametrize(
    "field",
    ["cost_price", "selling_price", "reorder_level"],
)
def test_product_creation_rejects_negative_values(field):
    data = {
        "name": "Wireless Mouse",
        "sku": "WM-001",
        "cost_price": Decimal("500.00"),
        "selling_price": Decimal("850.00"),
        "reorder_level": Decimal("5.000"),
    }

    data[field] = Decimal("-1")

    with pytest.raises(ValidationError):
        ProductCreate(**data)


def test_product_creation_rejects_invalid_decimal_precision():
    with pytest.raises(ValidationError):
        ProductCreate(
            name="Wireless Mouse",
            sku="WM-001",
            cost_price=Decimal("500.123"),
            selling_price=Decimal("850.00"),
        )


def test_product_can_be_created_without_category():
    product = ProductCreate(
        name="Wireless Mouse",
        sku="WM-001",
        category_id=None,
        cost_price=Decimal("500.00"),
        selling_price=Decimal("850.00"),
    )

    assert product.category_id is None


def test_product_update_can_clear_category():
    update = ProductUpdate(category_id=None)

    assert update.model_dump(exclude_unset=True) == {
        "category_id": None
    }


def test_product_update_rejects_empty_payload():
    with pytest.raises(ValidationError):
        ProductUpdate()


def test_product_update_accepts_valid_partial_data():
    update = ProductUpdate(
        selling_price=Decimal("900.00"),
    )

    assert update.model_dump(exclude_unset=True) == {
        "selling_price": Decimal("900.00")
    }


@pytest.mark.parametrize(
    "field",
    [
        "name",
        "sku",
        "unit_of_measure",
        "cost_price",
        "selling_price",
        "reorder_level",
        "is_active",
    ],
)
def test_product_update_rejects_null_required_fields(field):
    with pytest.raises(ValidationError):
        ProductUpdate(**{field: None})


def test_product_description_can_be_cleared():
    update = ProductUpdate(description=None)

    assert update.model_dump(exclude_unset=True) == {
        "description": None
    }
