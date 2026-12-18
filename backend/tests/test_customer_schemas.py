
import pytest
from pydantic import ValidationError

from app.schemas.customer import (
    CustomerCreate,
    CustomerUpdate,
)


def test_valid_customer_creation():
    customer = CustomerCreate(
        name="John Kamau",
        email="john@example.com",
        phone="+254712345678",
        address="Nairobi, Kenya",
    )

    assert customer.name == "John Kamau"
    assert customer.email == "john@example.com"
    assert customer.phone == "+254712345678"
    assert customer.address == "Nairobi, Kenya"


def test_customer_creation_with_optional_fields_omitted():
    customer = CustomerCreate(
        name="John Kamau",
    )

    assert customer.email is None
    assert customer.phone is None
    assert customer.address is None


def test_customer_strings_are_trimmed():
    customer = CustomerCreate(
        name="  John Kamau  ",
        email="  john@example.com  ",
        phone="  +254712345678  ",
        address="  Nairobi, Kenya  ",
    )

    assert customer.name == "John Kamau"
    assert customer.email == "john@example.com"
    assert customer.phone == "+254712345678"
    assert customer.address == "Nairobi, Kenya"


def test_customer_creation_rejects_empty_name():
    with pytest.raises(ValidationError):
        CustomerCreate(name="")


def test_customer_creation_rejects_whitespace_name():
    with pytest.raises(ValidationError):
        CustomerCreate(name="   ")


def test_customer_creation_rejects_missing_name():
    with pytest.raises(ValidationError):
        CustomerCreate()


def test_customer_creation_rejects_invalid_email():
    with pytest.raises(ValidationError):
        CustomerCreate(
            name="John Kamau",
            email="not-an-email",
        )


def test_blank_optional_fields_become_none():
    customer = CustomerCreate(
        name="John Kamau",
        email="   ",
        phone="   ",
        address="   ",
    )

    assert customer.email is None
    assert customer.phone is None
    assert customer.address is None


def test_customer_creation_rejects_name_over_150_characters():
    with pytest.raises(ValidationError):
        CustomerCreate(name="A" * 151)


def test_customer_creation_rejects_phone_over_30_characters():
    with pytest.raises(ValidationError):
        CustomerCreate(
            name="John Kamau",
            phone="1" * 31,
        )


def test_customer_update_accepts_valid_partial_data():
    update = CustomerUpdate(
        phone="+254700000000",
    )

    assert update.model_dump(exclude_unset=True) == {
        "phone": "+254700000000"
    }


def test_customer_update_can_clear_optional_fields():
    update = CustomerUpdate(
        email=None,
        phone=None,
        address=None,
    )

    assert update.model_dump(exclude_unset=True) == {
        "email": None,
        "phone": None,
        "address": None,
    }


def test_customer_update_rejects_empty_payload():
    with pytest.raises(ValidationError):
        CustomerUpdate()


def test_customer_update_rejects_null_name():
    with pytest.raises(ValidationError):
        CustomerUpdate(name=None)


def test_customer_update_rejects_empty_name():
    with pytest.raises(ValidationError):
        CustomerUpdate(name="   ")


def test_customer_update_rejects_invalid_email():
    with pytest.raises(ValidationError):
        CustomerUpdate(email="invalid-email")


def test_customer_update_rejects_name_over_150_characters():
    with pytest.raises(ValidationError):
        CustomerUpdate(name="A" * 151)