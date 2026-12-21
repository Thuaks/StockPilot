
import uuid

import pytest

from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.customer import Customer
from app.models.sale import Sale
from app.models.user import User
from app.services.customer import (
    CustomerNotFoundError,
    create_customer,
    delete_customer,
    get_customer,
    get_customers,
    update_customer,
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
    """Provide a user who performs customer operations."""

    return create_user()


@pytest.fixture
def customer_data():
    """Provide valid customer creation data."""

    def _customer_data(**overrides):
        data = {
            "name": "John Kamau",
            "email": "john@example.com",
            "phone": "+254712345678",
            "address": "Nairobi, Kenya",
        }

        data.update(overrides)

        return data

    return _customer_data


def test_create_customer_successfully(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    assert customer.id is not None
    assert customer.business_id == business.id
    assert customer.name == "John Kamau"
    assert customer.email == "john@example.com"
    assert customer.phone == "+254712345678"
    assert customer.address == "Nairobi, Kenya"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="CUSTOMER_CREATED",
            entity_type="Customer",
            entity_id=customer.id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details == {
        "name": "John Kamau",
        "email": "john@example.com",
        "phone": "+254712345678",
        "address": "Nairobi, Kenya",
    }


def test_create_customer_without_optional_fields(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        name="Jane Wanjiku",
        actor_user_id=actor_user.id,
    )

    assert customer.name == "Jane Wanjiku"
    assert customer.email is None
    assert customer.phone is None
    assert customer.address is None


def test_get_customer_successfully(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    retrieved_customer = get_customer(
        db_session,
        business.id,
        customer.id,
    )

    assert retrieved_customer.id == customer.id
    assert retrieved_customer.name == customer.name


def test_get_customer_rejects_nonexistent_customer(
    db_session,
    create_business,
):
    business = create_business()

    with pytest.raises(CustomerNotFoundError):
        get_customer(
            db_session,
            business.id,
            uuid.uuid4(),
        )


def test_customer_cannot_be_accessed_from_another_business(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()
    another_business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    with pytest.raises(CustomerNotFoundError):
        get_customer(
            db_session,
            another_business.id,
            customer.id,
        )


def test_get_customers_returns_only_business_customers(
    db_session,
    create_business,
    actor_user,
):
    business = create_business()
    another_business = create_business()

    first_customer = create_customer(
        db_session,
        business.id,
        "John Kamau",
        actor_user_id=actor_user.id,
    )

    second_customer = create_customer(
        db_session,
        business.id,
        "Jane Wanjiku",
        actor_user_id=actor_user.id,
    )

    create_customer(
        db_session,
        another_business.id,
        "Foreign Customer",
        actor_user_id=actor_user.id,
    )

    customers = get_customers(
        db_session,
        business.id,
    )

    customer_ids = {
        customer.id for customer in customers
    }

    assert customer_ids == {
        first_customer.id,
        second_customer.id,
    }


def test_get_customers_returns_empty_list_for_business_without_customers(
    db_session,
    create_business,
):
    business = create_business()

    customers = get_customers(
        db_session,
        business.id,
    )

    assert customers == []


def test_update_customer_successfully(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    updated_customer = update_customer(
        db_session,
        business.id,
        customer.id,
        {
            "name": "Updated Customer",
            "phone": "+254700000000",
        },
        actor_user_id=actor_user.id,
    )

    assert updated_customer.name == "Updated Customer"
    assert updated_customer.phone == "+254700000000"
    assert updated_customer.email == "john@example.com"
    assert updated_customer.address == "Nairobi, Kenya"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="CUSTOMER_UPDATED",
            entity_type="Customer",
            entity_id=customer.id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["changes"] == {
        "name": {
            "old": "John Kamau",
            "new": "Updated Customer",
        },
        "phone": {
            "old": "+254712345678",
            "new": "+254700000000",
        },
    }


def test_update_customer_can_clear_optional_fields(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    updated_customer = update_customer(
        db_session,
        business.id,
        customer.id,
        {
            "email": None,
            "phone": None,
            "address": None,
        },
        actor_user_id=actor_user.id,
    )

    assert updated_customer.email is None
    assert updated_customer.phone is None
    assert updated_customer.address is None


def test_update_customer_rejects_customer_from_another_business(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()
    another_business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    with pytest.raises(CustomerNotFoundError):
        update_customer(
            db_session,
            another_business.id,
            customer.id,
            {"name": "Unauthorized Update"},
            actor_user_id=actor_user.id,
        )


def test_delete_customer_successfully(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    customer_id = customer.id

    delete_customer(
        db_session,
        business.id,
        customer_id,
        actor_user_id=actor_user.id,
    )

    assert db_session.get(Customer, customer_id) is None

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="CUSTOMER_DELETED",
            entity_type="Customer",
            entity_id=customer_id,
        )
        .one()
    )

    assert audit_log.user_id == actor_user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["name"] == "John Kamau"


def test_delete_customer_rejects_customer_from_another_business(
    db_session,
    create_business,
    actor_user,
    customer_data,
):
    business = create_business()
    another_business = create_business()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    with pytest.raises(CustomerNotFoundError):
        delete_customer(
            db_session,
            another_business.id,
            customer.id,
            actor_user_id=actor_user.id,
        )


def test_deleting_customer_preserves_historical_sales(
    db_session,
    create_business,
    create_user,
    actor_user,
    customer_data,
):
    business = create_business()
    user = create_user()

    customer = create_customer(
        db_session,
        business.id,
        **customer_data(),
        actor_user_id=actor_user.id,
    )

    sale = Sale(
        business_id=business.id,
        customer_id=customer.id,
        sale_number=f"SALE-{uuid.uuid4().hex[:8].upper()}",
        subtotal=1000,
        discount_amount=0,
        tax_amount=0,
        total_amount=1000,
        status="Completed",
        payment_status="Paid",
        sale_source="MANUAL",
        created_by=user.id,
    )

    db_session.add(sale)
    db_session.commit()

    sale_id = sale.id
    customer_id = customer.id

    delete_customer(
        db_session,
        business.id,
        customer_id,
        actor_user_id=actor_user.id,
    )

    preserved_sale = db_session.get(
        Sale,
        sale_id,
    )

    assert preserved_sale is not None
    assert preserved_sale.id == sale_id
    assert preserved_sale.business_id == business.id
    assert preserved_sale.customer_id is None
    assert preserved_sale.total_amount == 1000
    assert preserved_sale.status == "Completed"

    deletion_audit_count = (
        db_session.query(AuditLog)
        .filter_by(
            action="CUSTOMER_DELETED",
            entity_type="Customer",
            entity_id=customer_id,
        )
        .count()
    )

    assert deletion_audit_count == 1
