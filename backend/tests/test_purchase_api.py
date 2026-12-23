import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.purchase import Purchase
from app.models.stock_movement import StockMovement
from app.models.supplier import Supplier
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Purchase API Test User",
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
            name=f"Purchase API Business {uuid.uuid4()}",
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
def create_supplier(db_session):
    """Create a supplier for a specific business."""

    def _create_supplier(business):
        supplier = Supplier(
            business_id=business.id,
            name="Nairobi Electronics Ltd",
            email="sales@example.com",
            phone="+254712345678",
            address="Nairobi, Kenya",
        )

        db_session.add(supplier)
        db_session.flush()

        return supplier

    return _create_supplier


@pytest.fixture
def create_product(db_session):
    """Create a product for a specific business."""

    def _create_product(business, **overrides):
        data = {
            "name": "Wireless Mouse",
            "sku": f"WM-{uuid.uuid4().hex[:8].upper()}",
            "description": "Wireless computer mouse",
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


@pytest.fixture
def purchase_data():
    """Provide valid purchase creation data."""

    def _purchase_data(supplier, product, **overrides):
        data = {
            "supplier_id": str(supplier.id),
            "purchase_number": (
                f"PO-{uuid.uuid4().hex[:8].upper()}"
            ),
            "tax_amount": "160.00",
            "items": [
                {
                    "product_id": str(product.id),
                    "quantity": "10.000",
                    "unit_cost": "500.00",
                }
            ],
        }

        data.update(overrides)

        return data

    return _purchase_data


@pytest.fixture
def create_purchase_record(
    db_session,
    create_user,
    create_supplier,
    create_product,
):
    """Create a purchase directly for endpoint tests."""

    def _create_purchase_record(
        business,
        user,
        status="Draft",
    ):
        supplier = create_supplier(business)
        product = create_product(business)

        purchase = Purchase(
            business_id=business.id,
            supplier_id=supplier.id,
            purchase_number=f"PO-{uuid.uuid4().hex[:8].upper()}",
            subtotal=Decimal("5000.00"),
            tax_amount=Decimal("160.00"),
            total_amount=Decimal("5160.00"),
            status=status,
            created_by=user.id,
        )

        db_session.add(purchase)
        db_session.flush()

        from app.models.purchase_item import PurchaseItem

        item = PurchaseItem(
            business_id=business.id,
            purchase_id=purchase.id,
            product_id=product.id,
            quantity=Decimal("10.000"),
            received_quantity=Decimal("0.000"),
            unit_cost=Decimal("500.00"),
            line_total=Decimal("5000.00"),
        )

        db_session.add(item)
        db_session.flush()
        db_session.refresh(purchase)

        return purchase, item, product

    return _create_purchase_record


def test_owner_can_create_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    create_supplier,
    create_product,
    authenticated_headers,
    purchase_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    supplier = create_supplier(business)
    product = create_product(business)

    response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json=purchase_data(supplier, product),
    )

    assert response.status_code == 201

    data = response.json()

    assert data["business_id"] == str(business.id)
    assert data["supplier_id"] == str(supplier.id)
    assert data["created_by"] == str(user.id)
    assert data["status"] == "Draft"
    assert data["subtotal"] == "5000.00"
    assert data["tax_amount"] == "160.00"
    assert data["total_amount"] == "5160.00"
    assert len(data["items"]) == 1

    assert data["items"][0]["product_id"] == str(product.id)
    assert data["items"][0]["quantity"] == "10.000"


def test_business_member_can_list_purchases(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_purchase_record(business, user)

    response = client.get(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["pages"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["business_id"] == str(business.id)


def test_business_member_can_retrieve_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    purchase, _, _ = create_purchase_record(business, user)

    response = client.get(
        f"/api/v1/purchases/{purchase.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(purchase.id)
    assert len(response.json()["items"]) == 1


def test_owner_can_update_draft_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    create_supplier,
    create_product,
    authenticated_headers,
    purchase_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    supplier = create_supplier(business)
    product = create_product(business)

    create_response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json=purchase_data(supplier, product),
    )

    purchase_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/purchases/{purchase_id}",
        headers=authenticated_headers(user, business),
        json={"tax_amount": "200.00"},
    )

    assert response.status_code == 200
    assert response.json()["tax_amount"] == "200.00"
    assert response.json()["total_amount"] == "5200.00"


def test_owner_can_delete_draft_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
    db_session,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    purchase, _, _ = create_purchase_record(business, user)
    purchase_id = purchase.id

    response = client.delete(
        f"/api/v1/purchases/{purchase_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    db_session.expire_all()
    assert db_session.get(Purchase, purchase_id) is None


def test_owner_can_receive_purchase_items(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
    db_session,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    purchase, item, product = create_purchase_record(
        business,
        user,
    )

    response = client.post(
        f"/api/v1/purchases/{purchase.id}/receive",
        headers=authenticated_headers(user, business),
        json={
            "items": [
                {
                    "purchase_item_id": str(item.id),
                    "quantity_received": "10.000",
                }
            ],
            "notes": "Initial delivery",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "Received"
    assert data["items"][0]["received_quantity"] == "10.000"

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert inventory.quantity_on_hand == Decimal("10.000")

    movement = db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert movement.movement_type == "IN"
    assert movement.reference_type == "purchase"
    assert movement.reference_id == purchase.id


def test_manager_can_create_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    create_supplier,
    create_product,
    authenticated_headers,
    purchase_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Manager")

    supplier = create_supplier(business)
    product = create_product(business)

    response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json=purchase_data(supplier, product),
    )

    assert response.status_code == 201


def test_staff_can_view_but_cannot_create_purchases(
    client,
    create_user,
    create_business,
    create_membership,
    create_supplier,
    create_product,
    authenticated_headers,
    purchase_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    supplier = create_supplier(business)
    product = create_product(business)

    headers = authenticated_headers(user, business)

    list_response = client.get(
        "/api/v1/purchases",
        headers=headers,
    )

    create_response = client.post(
        "/api/v1/purchases",
        headers=headers,
        json=purchase_data(supplier, product),
    )

    assert list_response.status_code == 200
    assert create_response.status_code == 403


@pytest.mark.parametrize(
    "method",
    ["patch", "delete"],
)
def test_staff_cannot_modify_or_delete_purchases(
    method,
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    purchase, _, _ = create_purchase_record(business, user)

    url = f"/api/v1/purchases/{purchase.id}"
    headers = authenticated_headers(user, business)

    if method == "patch":
        response = client.patch(
            url,
            headers=headers,
            json={"tax_amount": "100.00"},
        )
    else:
        response = client.delete(
            url,
            headers=headers,
        )

    assert response.status_code == 403


def test_staff_cannot_receive_purchase_stock(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    purchase, item, _ = create_purchase_record(business, user)

    response = client.post(
        f"/api/v1/purchases/{purchase.id}/receive",
        headers=authenticated_headers(user, business),
        json={
            "items": [
                {
                    "purchase_item_id": str(item.id),
                    "quantity_received": "1.000",
                }
            ]
        },
    )

    assert response.status_code == 403


def test_business_cannot_access_another_business_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    foreign_purchase, _, _ = create_purchase_record(
        another_business,
        user,
    )

    response = client.get(
        f"/api/v1/purchases/{foreign_purchase.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_purchase_listing_is_business_scoped(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    create_purchase_record(business, user)
    create_purchase_record(another_business, user)

    response = client.get(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["pages"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["business_id"] == str(business.id)


def test_nonexistent_purchase_returns_404(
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
        f"/api/v1/purchases/{uuid.uuid4()}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_duplicate_purchase_number_returns_409(
    client,
    create_user,
    create_business,
    create_membership,
    create_supplier,
    create_product,
    authenticated_headers,
    purchase_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    supplier = create_supplier(business)
    product = create_product(business)

    data = purchase_data(supplier, product)

    first_response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json=data,
    )

    second_response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json=data,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_purchase_creation_rejects_supplier_from_another_business(
    client,
    create_user,
    create_business,
    create_membership,
    create_supplier,
    create_product,
    authenticated_headers,
    purchase_data,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    foreign_supplier = create_supplier(another_business)
    product = create_product(business)

    response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json=purchase_data(foreign_supplier, product),
    )

    assert response.status_code == 404


def test_purchase_creation_rejects_product_from_another_business(
    client,
    create_user,
    create_business,
    create_membership,
    create_supplier,
    create_product,
    authenticated_headers,
    purchase_data,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    supplier = create_supplier(business)
    foreign_product = create_product(another_business)

    response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json=purchase_data(supplier, foreign_product),
    )

    assert response.status_code == 404


def test_received_purchase_cannot_be_updated(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    purchase, _, _ = create_purchase_record(
        business,
        user,
        status="Received",
    )

    response = client.patch(
        f"/api/v1/purchases/{purchase.id}",
        headers=authenticated_headers(user, business),
        json={"tax_amount": "200.00"},
    )

    assert response.status_code == 409


def test_received_purchase_cannot_be_deleted(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    purchase, _, _ = create_purchase_record(
        business,
        user,
        status="Partially Received",
    )

    response = client.delete(
        f"/api/v1/purchases/{purchase.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 409


def test_purchase_creation_rejects_invalid_data(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
        json={
            "purchase_number": "",
            "items": [],
        },
    )

    assert response.status_code == 422


def test_purchase_endpoints_require_authentication(
    client,
):
    response = client.get("/api/v1/purchases")

    assert response.status_code == 401
def test_manager_can_update_draft_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Manager")

    purchase, _, _ = create_purchase_record(business, user)

    response = client.patch(
        f"/api/v1/purchases/{purchase.id}",
        headers=authenticated_headers(user, business),
        json={"tax_amount": "200.00"},
    )

    assert response.status_code == 200
    assert response.json()["tax_amount"] == "200.00"
    assert response.json()["total_amount"] == "5200.00"


def test_manager_can_delete_draft_purchase(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
    db_session,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Manager")

    purchase, _, _ = create_purchase_record(business, user)
    purchase_id = purchase.id

    response = client.delete(
        f"/api/v1/purchases/{purchase_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    db_session.expire_all()
    assert db_session.get(Purchase, purchase_id) is None


def test_manager_can_receive_purchase_stock(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
    db_session,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Manager")

    purchase, item, product = create_purchase_record(
        business,
        user,
    )

    response = client.post(
        f"/api/v1/purchases/{purchase.id}/receive",
        headers=authenticated_headers(user, business),
        json={
            "items": [
                {
                    "purchase_item_id": str(item.id),
                    "quantity_received": "10.000",
                }
            ],
            "notes": "Manager received delivery",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Received"

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert inventory.quantity_on_hand == Decimal("10.000")


def test_cancelled_purchase_receiving_returns_409(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    purchase, item, _ = create_purchase_record(
        business,
        user,
        status="Cancelled",
    )

    response = client.post(
        f"/api/v1/purchases/{purchase.id}/receive",
        headers=authenticated_headers(user, business),
        json={
            "items": [
                {
                    "purchase_item_id": str(item.id),
                    "quantity_received": "1.000",
                }
            ]
        },
    )

    assert response.status_code == 409


def test_purchase_listing_supports_pagination(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    for _ in range(5):
        create_purchase_record(business, user)

    headers = authenticated_headers(user, business)

    first_response = client.get(
        "/api/v1/purchases?page=1&page_size=2",
        headers=headers,
    )

    second_response = client.get(
        "/api/v1/purchases?page=2&page_size=2",
        headers=headers,
    )

    third_response = client.get(
        "/api/v1/purchases?page=3&page_size=2",
        headers=headers,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert third_response.status_code == 200

    first_page = first_response.json()
    second_page = second_response.json()
    third_page = third_response.json()

    assert first_page["total"] == 5
    assert first_page["page"] == 1
    assert first_page["page_size"] == 2
    assert first_page["pages"] == 3
    assert len(first_page["items"]) == 2

    assert second_page["total"] == 5
    assert second_page["page"] == 2
    assert len(second_page["items"]) == 2

    assert third_page["total"] == 5
    assert third_page["page"] == 3
    assert len(third_page["items"]) == 1

    first_ids = {
        item["id"]
        for item in first_page["items"]
    }

    second_ids = {
        item["id"]
        for item in second_page["items"]
    }

    third_ids = {
        item["id"]
        for item in third_page["items"]
    }

    assert first_ids.isdisjoint(second_ids)
    assert first_ids.isdisjoint(third_ids)
    assert second_ids.isdisjoint(third_ids)

    all_ids = first_ids | second_ids | third_ids

    assert len(all_ids) == 5


@pytest.mark.parametrize(
    "query",
    [
        "page=0",
        "page=-1",
        "page_size=0",
        "page_size=101",
    ],
)
def test_purchase_listing_rejects_invalid_pagination(
    query,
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
        f"/api/v1/purchases?{query}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 422


def test_purchase_listing_returns_empty_paginated_response_for_another_business(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    create_purchase_record(another_business, user)

    response = client.get(
        "/api/v1/purchases",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["items"] == []
    assert data["total"] == 0
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["pages"] == 0


def test_receiving_purchase_rejects_duplicate_item_ids(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_purchase_record,
    db_session,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    purchase, item, product = create_purchase_record(
        business,
        user,
    )

    response = client.post(
        f"/api/v1/purchases/{purchase.id}/receive",
        headers=authenticated_headers(user, business),
        json={
            "items": [
                {
                    "purchase_item_id": str(item.id),
                    "quantity_received": "5.000",
                },
                {
                    "purchase_item_id": str(item.id),
                    "quantity_received": "5.000",
                },
            ]
        },
    )

    assert response.status_code == 422

    db_session.refresh(purchase)
    db_session.refresh(item)

    assert purchase.status == "Draft"
    assert item.received_quantity == Decimal("0.000")

    assert db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).count() == 0

    assert db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).count() == 0
