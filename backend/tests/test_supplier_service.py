
import uuid
from decimal import Decimal

import pytest

from app.models.audit_log import AuditLog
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
def actor_user(create_user):
    """Provide an authenticated actor for service operations."""

    return create_user()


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
    actor_user,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
    )

    assert supplier.id is not None
    assert supplier.business_id == business.id
    assert supplier.name == "Nairobi Electronics Ltd"
    assert supplier.email == "sales@example.com"
    assert supplier.phone == "+254712345678"
    assert supplier.address == "Nairobi, Kenya"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="SUPPLIER_CREATED",
            entity_type="Supplier",
            entity_id=supplier.id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details == {
        "name": "Nairobi Electronics Ltd",
        "email": "sales@example.com",
        "phone": "+254712345678",
        "address": "Nairobi, Kenya",
    }


def test_create_supplier_without_optional_fields(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        name="Local Wholesaler",
        actor_user_id=actor_user.id,
    )

    assert supplier.name == "Local Wholesaler"
    assert supplier.email is None
    assert supplier.phone is None
    assert supplier.address is None


def test_get_supplier_successfully(
    db_session,
    create_business,
    actor_user,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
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
    actor_user,
    supplier_data,
):
    business = create_business()
    another_business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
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
    actor_user,
):
    business = create_business()
    another_business = create_business()

    first_supplier = create_supplier(
        db_session,
        business.id,
        "Supplier One",
        actor_user_id=actor_user.id,
    )

    second_supplier = create_supplier(
        db_session,
        business.id,
        "Supplier Two",
        actor_user_id=actor_user.id,
    )

    create_supplier(
        db_session,
        another_business.id,
        "Foreign Supplier",
        actor_user_id=actor_user.id,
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
    actor_user,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
    )

    updated_supplier = update_supplier(
        db_session,
        business.id,
        supplier.id,
        {
            "name": "Updated Electronics Ltd",
            "phone": "+254700000000",
        },
        actor_user_id=actor_user.id,
    )

    assert updated_supplier.name == "Updated Electronics Ltd"
    assert updated_supplier.phone == "+254700000000"
    assert updated_supplier.email == "sales@example.com"
    assert updated_supplier.address == "Nairobi, Kenya"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="SUPPLIER_UPDATED",
            entity_type="Supplier",
            entity_id=supplier.id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["name"] == "Updated Electronics Ltd"
    assert audit_log.details["changes"] == {
        "name": {
            "old": "Nairobi Electronics Ltd",
            "new": "Updated Electronics Ltd",
        },
        "phone": {
            "old": "+254712345678",
            "new": "+254700000000",
        },
    }


def test_update_supplier_can_clear_optional_fields(
    db_session,
    create_business,
    actor_user,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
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
        actor_user_id=actor_user.id,
    )

    assert updated_supplier.email is None
    assert updated_supplier.phone is None
    assert updated_supplier.address is None


def test_update_supplier_rejects_supplier_from_another_business(
    db_session,
    create_business,
    actor_user,
    supplier_data,
):
    business = create_business()
    another_business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
    )

    with pytest.raises(SupplierNotFoundError):
        update_supplier(
            db_session,
            another_business.id,
            supplier.id,
            {"name": "Unauthorized Update"},
            actor_user_id=actor_user.id,
        )


def test_delete_supplier_successfully(
    db_session,
    create_business,
    actor_user,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
    )

    supplier_id = supplier.id

    delete_supplier(
        db_session,
        business.id,
        supplier_id,
        actor_user_id=actor_user.id,
    )

    assert db_session.get(Supplier, supplier_id) is None

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="SUPPLIER_DELETED",
            entity_type="Supplier",
            entity_id=supplier_id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["name"] == "Nairobi Electronics Ltd"
    assert audit_log.details["email"] == "sales@example.com"


def test_delete_supplier_rejects_supplier_from_another_business(
    db_session,
    create_business,
    actor_user,
    supplier_data,
):
    business = create_business()
    another_business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
    )

    with pytest.raises(SupplierNotFoundError):
        delete_supplier(
            db_session,
            another_business.id,
            supplier.id,
            actor_user_id=actor_user.id,
        )


def test_supplier_with_purchase_history_cannot_be_deleted(
    db_session,
    create_business,
    actor_user,
    supplier_data,
):
    business = create_business()

    supplier = create_supplier(
        db_session,
        business.id,
        **supplier_data(),
        actor_user_id=actor_user.id,
    )

    purchase = Purchase(
        business_id=business.id,
        supplier_id=supplier.id,
        purchase_number=f"PO-{uuid.uuid4().hex[:8].upper()}",
        subtotal=Decimal("1000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("1000.00"),
        status="Draft",
        created_by=actor_user.id,
    )

    db_session.add(purchase)
    db_session.commit()

    with pytest.raises(SupplierHasPurchasesError):
        delete_supplier(
            db_session,
            business.id,
            supplier.id,
            actor_user_id=actor_user.id,
        )

    preserved_supplier = db_session.get(
        Supplier,
        supplier.id,
    )

    assert preserved_supplier is not None
    assert preserved_supplier.id == supplier.id

    deletion_audit_count = (
        db_session.query(AuditLog)
        .filter_by(
            action="SUPPLIER_DELETED",
            entity_type="Supplier",
            entity_id=supplier.id,
        )
        .count()
    )

    assert deletion_audit_count == 0
