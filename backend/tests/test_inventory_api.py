
import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Inventory Test User",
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
            name=f"Inventory Test Business {uuid.uuid4()}",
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
def create_product(db_session):
    """Create a product for a specific business."""

    def _create_product(business, **overrides):
        data = {
            "name": "Wireless Mouse",
            "sku": f"WM-{uuid.uuid4().hex[:8].upper()}",
            "description": "Wireless optical mouse",
            "unit_of_measure": "piece",
            "cost_price": Decimal("500.00"),
            "selling_price": Decimal("850.00"),
            "reorder_level": Decimal("5.000"),
            "is_active": True,
        }

        data.update(overrides)

        product = Product(
            business_id=business.id,
            **data,
        )

        db_session.add(product)
        db_session.flush()

        return product

    return _create_product


def test_owner_can_receive_stock(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    response = client.post(
        "/api/v1/inventory/stock-in",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(product.id),
            "quantity": "20.000",
            "unit_cost": "500.00",
            "notes": "Initial stock received",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["inventory"]["product_id"] == str(product.id)
    assert Decimal(data["inventory"]["quantity_on_hand"]) == Decimal("20.000")
    assert Decimal(data["inventory"]["average_cost"]) == Decimal("500.00")

    assert data["movement"]["movement_type"] == "IN"
    assert Decimal(data["movement"]["quantity"]) == Decimal("20.000")
    assert data["movement"]["created_by"] == str(user.id)


def test_business_member_can_list_inventory(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    db_session.add(
        Inventory(
            business_id=business.id,
            product_id=product.id,
            quantity_on_hand=Decimal("15.000"),
            average_cost=Decimal("500.00"),
        )
    )
    db_session.flush()

    response = client.get(
        "/api/v1/inventory",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["product_id"] == str(product.id)
    assert Decimal(response.json()[0]["quantity_on_hand"]) == Decimal("15.000")


def test_business_member_can_retrieve_product_inventory(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    db_session.add(
        Inventory(
            business_id=business.id,
            product_id=product.id,
            quantity_on_hand=Decimal("25.000"),
            average_cost=Decimal("450.00"),
        )
    )
    db_session.flush()

    response = client.get(
        f"/api/v1/inventory/{product.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["product_id"] == str(product.id)
    assert Decimal(response.json()["quantity_on_hand"]) == Decimal("25.000")


def test_retrieving_product_without_inventory_returns_404(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    response = client.get(
        f"/api/v1/inventory/{product.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_staff_can_receive_stock(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    product = create_product(business)

    response = client.post(
        "/api/v1/inventory/stock-in",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(product.id),
            "quantity": "10.000",
            "unit_cost": "500.00",
        },
    )

    assert response.status_code == 201


def test_staff_can_remove_stock(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    product = create_product(business)

    db_session.add(
        Inventory(
            business_id=business.id,
            product_id=product.id,
            quantity_on_hand=Decimal("20.000"),
            average_cost=Decimal("500.00"),
        )
    )
    db_session.flush()

    response = client.post(
        "/api/v1/inventory/stock-out",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(product.id),
            "quantity": "5.000",
            "notes": "Stock sold",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert Decimal(data["inventory"]["quantity_on_hand"]) == Decimal("15.000")
    assert data["movement"]["movement_type"] == "OUT"


def test_staff_cannot_make_stock_adjustments(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    product = create_product(business)

    response = client.post(
        "/api/v1/inventory/adjustments",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(product.id),
            "adjustment_type": "INCREASE",
            "quantity": "5.000",
            "notes": "Stock count correction",
        },
    )

    assert response.status_code == 403


def test_owner_can_adjust_stock(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    db_session.add(
        Inventory(
            business_id=business.id,
            product_id=product.id,
            quantity_on_hand=Decimal("10.000"),
            average_cost=Decimal("500.00"),
        )
    )
    db_session.flush()

    response = client.post(
        "/api/v1/inventory/adjustments",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(product.id),
            "adjustment_type": "INCREASE",
            "quantity": "5.000",
            "notes": "Physical stock count correction",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert Decimal(data["inventory"]["quantity_on_hand"]) == Decimal("15.000")
    assert Decimal(data["inventory"]["average_cost"]) == Decimal("500.00")
    assert data["movement"]["movement_type"] == "ADJUSTMENT_IN"


def test_stock_out_rejects_insufficient_stock(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    db_session.add(
        Inventory(
            business_id=business.id,
            product_id=product.id,
            quantity_on_hand=Decimal("5.000"),
            average_cost=Decimal("500.00"),
        )
    )
    db_session.flush()

    response = client.post(
        "/api/v1/inventory/stock-out",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(product.id),
            "quantity": "10.000",
        },
    )

    assert response.status_code == 409
    assert "Insufficient stock" in response.json()["detail"]


def test_stock_operation_rejects_product_from_another_business(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    foreign_product = create_product(another_business)

    response = client.post(
        "/api/v1/inventory/stock-in",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(foreign_product.id),
            "quantity": "10.000",
            "unit_cost": "500.00",
        },
    )

    assert response.status_code == 404


def test_business_cannot_view_another_business_inventory(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    foreign_product = create_product(another_business)

    db_session.add(
        Inventory(
            business_id=another_business.id,
            product_id=foreign_product.id,
            quantity_on_hand=Decimal("30.000"),
            average_cost=Decimal("600.00"),
        )
    )
    db_session.flush()

    response = client.get(
        f"/api/v1/inventory/{foreign_product.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_business_member_can_view_stock_movement_history(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    db_session.add(
        StockMovement(
            business_id=business.id,
            product_id=product.id,
            movement_type="IN",
            quantity=Decimal("10.000"),
            unit_cost=Decimal("500.00"),
            created_by=user.id,
            notes="Initial stock",
        )
    )
    db_session.flush()

    response = client.get(
        "/api/v1/inventory/movements",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["pages"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["product_id"] == str(product.id)
    assert data["items"][0]["movement_type"] == "IN"


def test_stock_movement_history_supports_pagination(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    for index in range(3):
        db_session.add(
            StockMovement(
                business_id=business.id,
                product_id=product.id,
                movement_type="IN",
                quantity=Decimal("5.000"),
                unit_cost=Decimal("500.00"),
                created_by=user.id,
                notes=f"Stock receipt {index}",
            )
        )

    db_session.flush()

    response = client.get(
        "/api/v1/inventory/movements",
        params={"page": 1, "page_size": 2},
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200

    first_page = response.json()

    assert first_page["total"] == 3
    assert first_page["page"] == 1
    assert first_page["page_size"] == 2
    assert first_page["pages"] == 2
    assert len(first_page["items"]) == 2

    second_response = client.get(
        "/api/v1/inventory/movements",
        params={"page": 2, "page_size": 2},
        headers=authenticated_headers(user, business),
    )

    assert second_response.status_code == 200

    second_page = second_response.json()

    assert second_page["total"] == 3
    assert second_page["page"] == 2
    assert second_page["page_size"] == 2
    assert second_page["pages"] == 2
    assert len(second_page["items"]) == 1

    first_page_ids = {
        movement["id"] for movement in first_page["items"]
    }
    second_page_ids = {
        movement["id"] for movement in second_page["items"]
    }

    assert first_page_ids.isdisjoint(second_page_ids)


def test_invalid_stock_quantity_returns_422(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_product,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    response = client.post(
        "/api/v1/inventory/stock-in",
        headers=authenticated_headers(user, business),
        json={
            "product_id": str(product.id),
            "quantity": "0",
            "unit_cost": "500.00",
        },
    )

    assert response.status_code == 422
