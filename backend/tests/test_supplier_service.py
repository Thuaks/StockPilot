
import uuid
from decimal import Decimal

import pytest

from app.models.business import Business
from app.models.purchase import Purchase
from app.models.supplier import Supplier
from app.models.user import User
from app.services.supplier import (
    SupplierHasPurchasesError,
    SupplierNotFoundError,
    create_supplier,
    delete_supplier,
    get_supplier,
    get_suppliers,
    update_supplier,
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
def supplier_data():
    """Provide valid supplier creation data."""

    def _supplier_data(**overrides):
        data = {
            "name": "Nairobi Electronics Ltd",
            "email": "sales@example.com",
            "phone": "+254712345678",
            "address": "Nairobi, Kenya",
        }

        data.update(overrides)

        return data

    return _supplier_data


def test_create_supplier_successfully(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    assert supplier.id is not None
    assert supplier.business_id == business.id
    assert supplier.name == "Nairobi Electronics Ltd"
    assert supplier.email == "sales@example.com"
    assert supplier.phone == "+254712345678"
    assert supplier.address == "Nairobi, Kenya"


def test_create_supplier_without_optional_fields(
    db_session,
    create_business,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        name="Local Wholesaler",
    )

    assert supplier.name == "Local Wholesaler"
    assert supplier.email is None
    assert supplier.phone is None
    assert supplier.address is None


def test_get_supplier_successfully(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    retrieved_supplier = get_supplier(
        db_session,
        business.id,
        supplier.id,
    )

    assert retrieved_supplier.id == supplier.id
    assert retrieved_supplier.name == supplier.name


def test_get_supplier_rejects_nonexistent_supplier(
    db_session,
    create_business,
):
    business = create_business()

    with pytest.raises(SupplierNotFoundError):
        get_supplier(
            db_session,
            business.id,
            uuid.uuid4(),
        )


def test_supplier_cannot_be_accessed_from_another_business(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()
    another_business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    with pytest.raises(SupplierNotFoundError):
        get_supplier(
            db_session,
            another_business.id,
            supplier.id,
        )


def test_get_suppliers_returns_only_business_suppliers(
    db_session,
    create_business,
):
    business = create_business()
    another_business = create_business()

    first_supplier = create_supplier(
        db_session,
        business.id,
        "Supplier One",
    )

    second_supplier = create_supplier(
        db_session,
        business.id,
        "Supplier Two",
    )

    create_supplier(
        db_session,
        another_business.id,
        "Foreign Supplier",
    )

    suppliers = get_suppliers(
        db_session,
        business.id,
    )

    supplier_ids = {
        supplier.id for supplier in suppliers
    }

    assert supplier_ids == {
        first_supplier.id,
        second_supplier.id,
    }


def test_get_suppliers_returns_empty_list_for_business_without_suppliers(
    db_session,
    create_business,
):
    business = create_business()

    suppliers = get_suppliers(
        db_session,
        business.id,
    )

    assert suppliers == []


def test_update_supplier_successfully(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    updated_supplier = update_supplier(
        db_session,
        business.id,
        supplier.id,
        {
            "name": "Updated Electronics Ltd",
            "phone": "+254700000000",
        },
    )

    assert updated_supplier.name == "Updated Electronics Ltd"
    assert updated_supplier.phone == "+254700000000"
    assert updated_supplier.email == "sales@example.com"
    assert updated_supplier.address == "Nairobi, Kenya"


def test_update_supplier_can_clear_optional_fields(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    updated_supplier = update_supplier(
        db_session,
        business.id,
        supplier.id,
        {
            "email": None,
            "phone": None,
            "address": None,
        },
    )

    assert updated_supplier.email is None
    assert updated_supplier.phone is None
    assert updated_supplier.address is None


def test_update_supplier_rejects_supplier_from_another_business(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()
    another_business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    with pytest.raises(SupplierNotFoundError):
        update_supplier(
            db_session,
            another_business.id,
            supplier.id,
            {"name": "Unauthorized Update"},
        )


def test_delete_supplier_successfully(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    delete_supplier(
        db_session,
        business.id,
        supplier.id,
    )

    assert db_session.get(Supplier, supplier.id) is None


def test_delete_supplier_rejects_supplier_from_another_business(
    db_session,
    create_business,
    supplier_data,
):
    business = create_business()
    another_business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    with pytest.raises(SupplierNotFoundError):
        delete_supplier(
            db_session,
            another_business.id,
            supplier.id,
        )


def test_supplier_with_purchase_history_cannot_be_deleted(
    db_session,
    create_business,
    create_user,
    supplier_data,
):
    business = create_business()
    user = create_user()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
    )

    purchase = Purchase(
        business_id=business.id,
        supplier_id=supplier.id,
        purchase_number=f"PO-{uuid.uuid4().hex[:8].upper()}",
        subtotal=Decimal("1000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("1000.00"),
        status="Draft",
        created_by=user.id,
    )

    db_session.add(purchase)
    db_session.commit()

    with pytest.raises(SupplierHasPurchasesError):
        delete_supplier(
            db_session,
            business.id,
            supplier.id,
        )

    preserved_supplier = db_session.get(
        Supplier,
        supplier.id,
    )

    assert preserved_supplier is not None
    assert preserved_supplier.id == supplier.id
