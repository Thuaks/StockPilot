
import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.category import Category
from app.models.product import Product
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Category Test User",
            email=f"{uuid.uuid4()}@example.com",
            password_hash=hash_password("TestPassword123"),
            is_active=True,
        )

        db_session.add(user)
        db_session.flush()

        return user

    return _create_user


@pytest.fixture
def create_business(db_session):
    """Create a test business."""

    def _create_business():
        business = Business(
            name="Category Test Business",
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
def create_membership(db_session):
    """Create a membership with a specified business role."""

    def _create_membership(user, business, role="Owner"):
        membership = BusinessMembership(
            user_id=user.id,
            business_id=business.id,
            role=role,
            is_active=True,
        )

        db_session.add(membership)
        db_session.flush()

        return membership

    return _create_membership


@pytest.fixture
def authenticated_headers():
    """Generate authentication and business context headers."""

    def _headers(user, business):
        token = create_access_token(str(user.id))

        return {
            "Authorization": f"Bearer {token}",
            "X-Business-ID": str(business.id),
        }

    return _headers


def test_owner_can_create_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/categories",
        headers=authenticated_headers(user, business),
        json={
            "name": "Electronics",
            "description": "Electronic products",
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Electronics"
    assert response.json()["description"] == "Electronic products"
    assert response.json()["business_id"] == str(business.id)

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="CATEGORY_CREATED",
            entity_type="Category",
        )
        .one()
    )

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id
    assert audit_log.entity_id == uuid.UUID(response.json()["id"])
    assert audit_log.details["name"] == "Electronics"
    assert audit_log.details["description"] == "Electronic products"


def test_business_member_can_list_categories(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    category = Category(
        business_id=business.id,
        name="Clothing",
        description="Clothing products",
    )

    db_session.add(category)
    db_session.flush()

    response = client.get(
        "/api/v1/categories",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Clothing"


def test_business_member_can_retrieve_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    category = Category(
        business_id=business.id,
        name="Groceries",
    )

    db_session.add(category)
    db_session.flush()

    response = client.get(
        f"/api/v1/categories/{category.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Groceries"


def test_owner_can_update_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    category = Category(
        business_id=business.id,
        name="Old Name",
        description="Old description",
    )

    db_session.add(category)
    db_session.flush()

    category_id = category.id

    response = client.patch(
        f"/api/v1/categories/{category_id}",
        headers=authenticated_headers(user, business),
        json={
            "name": "New Name",
            "description": "Updated description",
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New Name"
    assert response.json()["description"] == "Updated description"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="CATEGORY_UPDATED",
            entity_type="Category",
            entity_id=category_id,
        )
        .one()
    )

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["name"] == "New Name"
    assert audit_log.details["changes"] == {
        "name": {
            "old": "Old Name",
            "new": "New Name",
        },
        "description": {
            "old": "Old description",
            "new": "Updated description",
        },
    }


def test_owner_can_delete_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    category = Category(
        business_id=business.id,
        name="Temporary Category",
        description="Temporary description",
    )

    db_session.add(category)
    db_session.flush()

    category_id = category.id

    response = client.delete(
        f"/api/v1/categories/{category_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    deleted_category = db_session.get(Category, category_id)
    assert deleted_category is None

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="CATEGORY_DELETED",
            entity_type="Category",
            entity_id=category_id,
        )
        .one()
    )

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["name"] == "Temporary Category"
    assert audit_log.details["description"] == "Temporary description"


def test_deleting_category_preserves_products_and_clears_category_reference(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    category = Category(
        business_id=business.id,
        name="Electronics",
    )

    db_session.add(category)
    db_session.flush()

    product = Product(
        business_id=business.id,
        category_id=category.id,
        name="Wireless Mouse",
        sku="WM-001",
        cost_price=Decimal("500.00"),
        selling_price=Decimal("850.00"),
    )

    db_session.add(product)
    db_session.flush()

    product_id = product.id
    category_id = category.id

    response = client.delete(
        f"/api/v1/categories/{category_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    db_session.expire_all()

    deleted_category = db_session.get(Category, category_id)
    remaining_product = db_session.get(Product, product_id)

    assert deleted_category is None
    assert remaining_product is not None
    assert remaining_product.category_id is None
    assert remaining_product.name == "Wireless Mouse"
    assert remaining_product.sku == "WM-001"

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="CATEGORY_DELETED",
            entity_id=category_id,
        )
        .one()
    )

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id


def test_duplicate_category_name_is_rejected(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    category = Category(
        business_id=business.id,
        name="Electronics",
    )

    db_session.add(category)
    db_session.flush()

    response = client.post(
        "/api/v1/categories",
        headers=authenticated_headers(user, business),
        json={
            "name": "Electronics",
        },
    )

    assert response.status_code == 409

    audit_count = (
        db_session.query(AuditLog)
        .filter_by(
            action="CATEGORY_CREATED",
            business_id=business.id,
        )
        .count()
    )

    assert audit_count == 0


def test_staff_can_view_but_cannot_create_categories(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    headers = authenticated_headers(user, business)

    list_response = client.get(
        "/api/v1/categories",
        headers=headers,
    )

    create_response = client.post(
        "/api/v1/categories",
        headers=headers,
        json={
            "name": "Restricted Category",
        },
    )

    assert list_response.status_code == 200
    assert create_response.status_code == 403


def test_staff_cannot_update_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    category = Category(
        business_id=business.id,
        name="Original Category",
        description="Original description",
    )
    db_session.add(category)
    db_session.flush()

    response = client.patch(
        f"/api/v1/categories/{category.id}",
        headers=authenticated_headers(user, business),
        json={
            "name": "Updated Category",
        },
    )

    assert response.status_code == 403


def test_staff_cannot_delete_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    category = Category(
        business_id=business.id,
        name="Protected Category",
        description="Must not be deleted by Staff",
    )
    db_session.add(category)
    db_session.flush()

    category_id = category.id

    response = client.delete(
        f"/api/v1/categories/{category_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403

    db_session.expire_all()
    assert db_session.get(Category, category_id) is not None



def test_business_cannot_access_another_business_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    category = Category(
        business_id=another_business.id,
        name="Private Category",
    )

    db_session.add(category)
    db_session.flush()

    response = client.get(
        f"/api/v1/categories/{category.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404
