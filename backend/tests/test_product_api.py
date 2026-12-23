
import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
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
            full_name="Product Test User",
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
            name="Product Test Business",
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


@pytest.fixture
def product_data():
    """Return valid product creation data."""

    return {
        "name": "Wireless Mouse",
        "sku": "WM-001",
        "description": "Wireless optical mouse",
        "unit_of_measure": "piece",
        "cost_price": "500.00",
        "selling_price": "850.00",
        "reorder_level": "5.000",
        "is_active": True,
    }


def test_owner_can_create_product(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    product_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/products",
        headers=authenticated_headers(user, business),
        json=product_data,
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Wireless Mouse"
    assert response.json()["sku"] == "WM-001"
    assert response.json()["business_id"] == str(business.id)


def test_business_member_can_list_products(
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

    product = Product(
        business_id=business.id,
        name="Keyboard",
        sku="KB-001",
        cost_price=Decimal("700.00"),
        selling_price=Decimal("1200.00"),
    )

    db_session.add(product)
    db_session.flush()

    response = client.get(
        "/api/v1/products",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Keyboard"


def test_business_member_can_retrieve_product(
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

    product = Product(
        business_id=business.id,
        name="Monitor",
        sku="MON-001",
        cost_price=Decimal("12000.00"),
        selling_price=Decimal("16000.00"),
    )

    db_session.add(product)
    db_session.flush()

    response = client.get(
        f"/api/v1/products/{product.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Monitor"


def test_owner_can_update_product(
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

    product = Product(
        business_id=business.id,
        name="Old Product Name",
        sku="OLD-001",
        cost_price=Decimal("500.00"),
        selling_price=Decimal("800.00"),
    )

    db_session.add(product)
    db_session.flush()

    response = client.patch(
        f"/api/v1/products/{product.id}",
        headers=authenticated_headers(user, business),
        json={
            "name": "Updated Product Name",
            "selling_price": "950.00",
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Product Name"
    assert Decimal(response.json()["selling_price"]) == Decimal("950.00")


def test_owner_can_deactivate_product(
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

    product = Product(
        business_id=business.id,
        name="Old Stock",
        sku="OLD-002",
        cost_price=Decimal("300.00"),
        selling_price=Decimal("500.00"),
    )

    db_session.add(product)
    db_session.flush()

    product_id = product.id

    response = client.delete(
        f"/api/v1/products/{product_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    db_session.expire_all()

    deactivated_product = db_session.get(Product, product_id)

    assert deactivated_product is not None
    assert deactivated_product.is_active is False


def test_duplicate_product_sku_is_rejected(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    product_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = Product(
        business_id=business.id,
        name="Existing Mouse",
        sku="WM-001",
        cost_price=Decimal("400.00"),
        selling_price=Decimal("700.00"),
    )

    db_session.add(product)
    db_session.flush()

    response = client.post(
        "/api/v1/products",
        headers=authenticated_headers(user, business),
        json=product_data,
    )

    assert response.status_code == 409


def test_product_cannot_use_another_business_category(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    product_data,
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

    product_data["category_id"] = str(category.id)

    response = client.post(
        "/api/v1/products",
        headers=authenticated_headers(user, business),
        json=product_data,
    )

    assert response.status_code == 404


def test_staff_can_view_but_cannot_modify_products(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    product_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    headers = authenticated_headers(user, business)

    list_response = client.get(
        "/api/v1/products",
        headers=headers,
    )

    create_response = client.post(
        "/api/v1/products",
        headers=headers,
        json=product_data,
    )

    assert list_response.status_code == 200
    assert create_response.status_code == 403


def test_staff_cannot_update_product(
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

    product = Product(
        business_id=business.id,
        name="Original Product",
        sku="STAFF-UPDATE-001",
        cost_price=Decimal("500.00"),
        selling_price=Decimal("800.00"),
    )
    db_session.add(product)
    db_session.flush()

    response = client.patch(
        f"/api/v1/products/{product.id}",
        headers=authenticated_headers(user, business),
        json={
            "name": "Updated Product",
        },
    )

    assert response.status_code == 403


def test_staff_cannot_deactivate_product(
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

    product = Product(
        business_id=business.id,
        name="Protected Product",
        sku="STAFF-DELETE-001",
        cost_price=Decimal("300.00"),
        selling_price=Decimal("500.00"),
        is_active=True,
    )
    db_session.add(product)
    db_session.flush()

    product_id = product.id

    response = client.delete(
        f"/api/v1/products/{product_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403

    db_session.expire_all()
    unchanged_product = db_session.get(Product, product_id)

    assert unchanged_product is not None
    assert unchanged_product.is_active is True



def test_business_cannot_access_another_business_product(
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

    product = Product(
        business_id=another_business.id,
        name="Private Product",
        sku="PRIVATE-001",
        cost_price=Decimal("100.00"),
        selling_price=Decimal("200.00"),
    )

    db_session.add(product)
    db_session.flush()

    response = client.get(
        f"/api/v1/products/{product.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_inactive_products_are_excluded_by_default(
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

    product = Product(
        business_id=business.id,
        name="Inactive Product",
        sku="INACTIVE-001",
        cost_price=Decimal("100.00"),
        selling_price=Decimal("200.00"),
        is_active=False,
    )

    db_session.add(product)
    db_session.flush()

    headers = authenticated_headers(user, business)

    default_response = client.get(
        "/api/v1/products",
        headers=headers,
    )

    inclusive_response = client.get(
        "/api/v1/products?include_inactive=true",
        headers=headers,
    )

    assert default_response.status_code == 200
    assert len(default_response.json()) == 0

    assert inclusive_response.status_code == 200
    assert len(inclusive_response.json()) == 1
    assert inclusive_response.json()[0]["is_active"] is False


def test_nonexistent_product_returns_404(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.get(
        f"/api/v1/products/{uuid.uuid4()}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404
