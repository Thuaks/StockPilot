
import pytest
from pydantic import ValidationError

from app.schemas.supplier import (
    SupplierCreate,
    SupplierUpdate,
)


def test_valid_supplier_creation():
    supplier = SupplierCreate(
        name="Nairobi Electronics Ltd",
        email="sales@nairobi-electronics.co.ke",
        phone="+254712345678",
        address="Nairobi, Kenya",
    )

    assert supplier.name == "Nairobi Electronics Ltd"
    assert supplier.email == "sales@nairobi-electronics.co.ke"
    assert supplier.phone == "+254712345678"
    assert supplier.address == "Nairobi, Kenya"


def test_supplier_creation_with_optional_fields_omitted():
    supplier = SupplierCreate(
        name="Nairobi Electronics Ltd",
    )

    assert supplier.email is None
    assert supplier.phone is None
    assert supplier.address is None


def test_supplier_strings_are_trimmed():
    supplier = SupplierCreate(
        name="  Nairobi Electronics Ltd  ",
        email="  sales@example.com  ",
        phone="  +254712345678  ",
        address="  Nairobi, Kenya  ",
    )

    assert supplier.name == "Nairobi Electronics Ltd"
    assert supplier.email == "sales@example.com"
    assert supplier.phone == "+254712345678"
    assert supplier.address == "Nairobi, Kenya"


def test_supplier_creation_rejects_empty_name():
    with pytest.raises(ValidationError):
        SupplierCreate(name="")


def test_supplier_creation_rejects_whitespace_name():
    with pytest.raises(ValidationError):
        SupplierCreate(name="   ")


def test_supplier_creation_rejects_missing_name():
    with pytest.raises(ValidationError):
        SupplierCreate()


def test_supplier_creation_rejects_invalid_email():
    with pytest.raises(ValidationError):
        SupplierCreate(
            name="Nairobi Electronics Ltd",
            email="not-an-email",
        )


def test_blank_optional_fields_become_none():
    supplier = SupplierCreate(
        name="Nairobi Electronics Ltd",
        email="   ",
        phone="   ",
        address="   ",
    )

    assert supplier.email is None
    assert supplier.phone is None
    assert supplier.address is None


def test_supplier_creation_rejects_name_over_150_characters():
    with pytest.raises(ValidationError):
        SupplierCreate(name="A" * 151)


def test_supplier_creation_rejects_phone_over_30_characters():
    with pytest.raises(ValidationError):
        SupplierCreate(
            name="Nairobi Electronics Ltd",
            phone="1" * 31,
        )


def test_supplier_update_accepts_valid_partial_data():
    update = SupplierUpdate(
        phone="+254700000000",
    )

    assert update.model_dump(exclude_unset=True) == {
        "phone": "+254700000000"
    }


def test_supplier_update_can_clear_optional_fields():
    update = SupplierUpdate(
        email=None,
        phone=None,
        address=None,
    )

    assert update.model_dump(exclude_unset=True) == {
        "email": None,
        "phone": None,
        "address": None,
    }


def test_supplier_update_rejects_empty_payload():
    with pytest.raises(ValidationError):
        SupplierUpdate()


def test_supplier_update_rejects_null_name():
    with pytest.raises(ValidationError):
        SupplierUpdate(name=None)


def test_supplier_update_rejects_empty_name():
    with pytest.raises(ValidationError):
        SupplierUpdate(name="   ")


def test_supplier_update_rejects_invalid_email():
    with pytest.raises(ValidationError):
        SupplierUpdate(email="invalid-email")


def test_supplier_update_rejects_name_over_150_characters():
    with pytest.raises(ValidationError):
        SupplierUpdate(name="A" * 151)
