
from decimal import Decimal
import uuid

import pytest

from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.user import User
from app.services.product import (
    ProductCategoryNotFoundError,
    ProductNotFoundError,
    ProductSKUConflictError,
    create_product,
    deactivate_product,
    get_product,
    get_products,
    update_product,
)


@pytest.fixture
def create_user(db_session):
    def _create_user():
        user = User(
            full_name="Product Service User",
            email=f"{uuid.uuid4()}@example.com",
            password_hash="test-hash",
            is_active=True,
        )
        db_session.add(user)
        db_session.flush()
        return user

    return _create_user


@pytest.fixture
def create_business(db_session):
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
def create_category(db_session):
    def _create_category(business):
        category = Category(
            business_id=business.id,
            name=f"Electronics {uuid.uuid4()}",
            description="Electronic products",
        )
        db_session.add(category)
        db_session.flush()
        return category

    return _create_category


@pytest.fixture
def product_data():
    def _product_data(**overrides):
        data = {
            "name": "Wireless Mouse",
            "sku": f"WM-{uuid.uuid4().hex[:8].upper()}",
            "description": "Wireless computer mouse",
            "unit_of_measure": "piece",
            "cost_price": Decimal("500.00"),
            "selling_price": Decimal("850.00"),
            "reorder_level": Decimal("5.000"),
            "is_active": True,
            "category_id": None,
        }
        data.update(overrides)
        return data

    return _product_data


def test_create_product_successfully(
    db_session,
    create_user,
    create_business,
    create_category,
    product_data,
):
    user = create_user()
    business = create_business()
    category = create_category(business)

    product = create_product(
        db_session,
        business.id,
        product_data(category_id=category.id),
        actor_user_id=user.id,
    )

    assert product.id is not None
    assert product.business_id == business.id
    assert product.category_id == category.id
    assert product.name == "Wireless Mouse"
    assert product.selling_price == Decimal("850.00")
    assert product.is_active is True

    audit = db_session.query(AuditLog).filter_by(
        entity_id=product.id,
        action="PRODUCT_CREATED",
    ).one()

    assert audit.user_id == user.id
    assert audit.business_id == business.id
    assert audit.entity_type == "Product"
    assert audit.details["name"] == product.name
    assert audit.details["sku"] == product.sku


def test_create_product_rejects_duplicate_sku(
    db_session,
    create_user,
    create_business,
    product_data,
):
    user = create_user()
    business = create_business()
    data = product_data()

    create_product(
        db_session,
        business.id,
        data,
        actor_user_id=user.id,
    )

    audit_count_before = db_session.query(AuditLog).count()

    with pytest.raises(ProductSKUConflictError):
        create_product(
            db_session,
            business.id,
            data,
            actor_user_id=user.id,
        )

    assert db_session.query(AuditLog).count() == audit_count_before


def test_create_product_rejects_category_from_another_business(
    db_session,
    create_user,
    create_business,
    create_category,
    product_data,
):
    user = create_user()
    business = create_business()
    another_business = create_business()
    foreign_category = create_category(another_business)

    with pytest.raises(ProductCategoryNotFoundError):
        create_product(
            db_session,
            business.id,
            product_data(category_id=foreign_category.id),
            actor_user_id=user.id,
        )


def test_update_product_successfully_records_changes(
    db_session,
    create_user,
    create_business,
    product_data,
):
    user = create_user()
    business = create_business()

    product = create_product(
        db_session,
        business.id,
        product_data(),
        actor_user_id=user.id,
    )

    updated_product = update_product(
        db_session,
        business.id,
        product.id,
        {
            "name": "Wireless Gaming Mouse",
            "selling_price": Decimal("1200.00"),
        },
        actor_user_id=user.id,
    )

    assert updated_product.name == "Wireless Gaming Mouse"
    assert updated_product.selling_price == Decimal("1200.00")
    assert updated_product.cost_price == Decimal("500.00")

    audit = db_session.query(AuditLog).filter_by(
        entity_id=product.id,
        action="PRODUCT_UPDATED",
    ).one()

    assert audit.user_id == user.id
    assert audit.details["changes"]["name"] == {
        "old": "Wireless Mouse",
        "new": "Wireless Gaming Mouse",
    }
    assert audit.details["changes"]["selling_price"] == {
        "old": "850.00",
        "new": "1200.00",
    }


def test_update_product_can_clear_category(
    db_session,
    create_user,
    create_business,
    create_category,
    product_data,
):
    user = create_user()
    business = create_business()
    category = create_category(business)

    product = create_product(
        db_session,
        business.id,
        product_data(category_id=category.id),
        actor_user_id=user.id,
    )

    updated_product = update_product(
        db_session,
        business.id,
        product.id,
        {"category_id": None},
        actor_user_id=user.id,
    )

    assert updated_product.category_id is None


def test_update_product_rejects_duplicate_sku(
    db_session,
    create_user,
    create_business,
    product_data,
):
    user = create_user()
    business = create_business()

    first_product = create_product(
        db_session,
        business.id,
        product_data(sku="SKU-001"),
        actor_user_id=user.id,
    )

    second_product = create_product(
        db_session,
        business.id,
        product_data(sku="SKU-002"),
        actor_user_id=user.id,
    )

    audit_count_before = db_session.query(AuditLog).count()

    with pytest.raises(ProductSKUConflictError):
        update_product(
            db_session,
            business.id,
            second_product.id,
            {"sku": first_product.sku},
            actor_user_id=user.id,
        )

    assert db_session.query(AuditLog).count() == audit_count_before


def test_product_cannot_be_accessed_from_another_business(
    db_session,
    create_user,
    create_business,
    product_data,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    product = create_product(
        db_session,
        business.id,
        product_data(),
        actor_user_id=user.id,
    )

    with pytest.raises(ProductNotFoundError):
        get_product(
            db_session,
            another_business.id,
            product.id,
        )


def test_get_product_rejects_nonexistent_product(
    db_session,
    create_business,
):
    business = create_business()

    with pytest.raises(ProductNotFoundError):
        get_product(
            db_session,
            business.id,
            uuid.uuid4(),
        )


def test_deactivate_product_preserves_inventory_and_records_audit(
    db_session,
    create_user,
    create_business,
    product_data,
):
    user = create_user()
    business = create_business()

    product = create_product(
        db_session,
        business.id,
        product_data(),
        actor_user_id=user.id,
    )

    inventory = Inventory(
        business_id=business.id,
        product_id=product.id,
        quantity_on_hand=Decimal("25.000"),
        average_cost=Decimal("500.00"),
    )
    db_session.add(inventory)
    db_session.flush()

    deactivated_product = deactivate_product(
        db_session,
        business.id,
        product.id,
        actor_user_id=user.id,
    )

    assert deactivated_product.is_active is False

    with pytest.raises(ProductNotFoundError):
        get_product(
            db_session,
            business.id,
            product.id,
        )

    preserved_product = get_product(
        db_session,
        business.id,
        product.id,
        include_inactive=True,
    )

    assert preserved_product.id == product.id
    assert preserved_product.is_active is False

    preserved_inventory = db_session.get(
        Inventory,
        inventory.id,
    )

    assert preserved_inventory is not None
    assert preserved_inventory.product_id == product.id
    assert preserved_inventory.quantity_on_hand == Decimal("25.000")

    audit = db_session.query(AuditLog).filter_by(
        entity_id=product.id,
        action="PRODUCT_DEACTIVATED",
    ).one()

    assert audit.user_id == user.id
    assert audit.business_id == business.id
    assert audit.details["is_active"] == {
        "old": True,
        "new": False,
    }


def test_product_listing_excludes_inactive_products_by_default(
    db_session,
    create_user,
    create_business,
    product_data,
):
    user = create_user()
    business = create_business()

    active_product = create_product(
        db_session,
        business.id,
        product_data(name="Active Product"),
        actor_user_id=user.id,
    )

    inactive_product = create_product(
        db_session,
        business.id,
        product_data(name="Inactive Product"),
        actor_user_id=user.id,
    )

    deactivate_product(
        db_session,
        business.id,
        inactive_product.id,
        actor_user_id=user.id,
    )

    active_products = get_products(
        db_session,
        business.id,
    )

    all_products = get_products(
        db_session,
        business.id,
        include_inactive=True,
    )

    assert active_product.id in {
        product.id for product in active_products
    }

    assert inactive_product.id not in {
        product.id for product in active_products
    }

    assert inactive_product.id in {
        product.id for product in all_products
    }
