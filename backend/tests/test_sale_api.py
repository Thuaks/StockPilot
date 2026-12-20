
import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.sale import Sale
from app.models.sale_item import SaleItem
from app.models.stock_movement import StockMovement
from app.models.user import User


# ---------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------


@pytest.fixture
def create_user(db_session):
    def _create_user():
        user = User(
            full_name="Sales API Test User",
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
    def _create_business():
        business = Business(
            name=f"Sales API Business {uuid.uuid4()}",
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
    def _headers(user, business):
        token = create_access_token(subject=str(user.id))

        return {
            "Authorization": f"Bearer {token}",
            "X-Business-ID": str(business.id),
        }

    return _headers


@pytest.fixture
def create_product(db_session):
    def _create_product(business, **overrides):
        defaults = {
            "business_id": business.id,
            "name": "Wireless Mouse",
            "sku": f"WM-{uuid.uuid4().hex[:10]}",
            "description": "Sales API test product",
            "unit_of_measure": "piece",
            "cost_price": Decimal("500.00"),
            "selling_price": Decimal("850.00"),
            "reorder_level": Decimal("5.000"),
            "is_active": True,
        }

        defaults.update(overrides)

        product = Product(**defaults)

        db_session.add(product)
        db_session.flush()

        return product

    return _create_product


@pytest.fixture
def sale_data():
    def _sale_data(product, **overrides):
        data = {
            "sale_number": f"SALE-{uuid.uuid4().hex[:10]}",
            "sale_source": "MANUAL",
            "discount_amount": "0.00",
            "tax_amount": "0.00",
            "items": [
                {
                    "product_id": str(product.id),
                    "quantity": "1.000",
                    "discount_amount": "0.00",
                    "tax_amount": "0.00",
                }
            ],
        }

        data.update(overrides)

        return data

    return _sale_data


@pytest.fixture
def create_sale_record(db_session, create_product):
    def _create_sale_record(
        business,
        user,
        status="Draft",
        sale_number=None,
        quantity=Decimal("1.000"),
        product=None,
    ):
        if product is None:
            product = create_product(business)

        if sale_number is None:
            sale_number = f"SALE-{uuid.uuid4().hex[:10]}"

        sale = Sale(
            business_id=business.id,
            customer_id=None,
            sale_number=sale_number,
            subtotal=Decimal("850.00"),
            discount_amount=Decimal("0.00"),
            tax_amount=Decimal("0.00"),
            total_amount=Decimal("850.00"),
            status=status,
            payment_status="Unpaid",
            sale_source="MANUAL",
            created_by=user.id,
        )

        db_session.add(sale)
        db_session.flush()

        item = SaleItem(
            business_id=business.id,
            sale_id=sale.id,
            product_id=product.id,
            product_name=product.name,
            product_description=product.description,
            sku=product.sku,
            quantity=quantity,
            unit_price=Decimal("850.00"),
            unit_cost=Decimal("500.00"),
            discount_amount=Decimal("0.00"),
            tax_amount=Decimal("0.00"),
            line_total=Decimal("850.00"),
        )

        db_session.add(item)
        db_session.flush()

        return sale, item, product

    return _create_sale_record


@pytest.fixture
def create_inventory(db_session):
    def _create_inventory(
        business,
        product,
        quantity=Decimal("10.000"),
    ):
        inventory = Inventory(
            business_id=business.id,
            product_id=product.id,
            quantity_on_hand=quantity,
            average_cost=Decimal("500.00"),
        )

        db_session.add(inventory)
        db_session.flush()

        return inventory

    return _create_inventory


# ---------------------------------------------------------------------
# Sale creation and retrieval
# ---------------------------------------------------------------------


def test_owner_can_create_sale(
    client,
    create_user,
    create_business,
    create_membership,
    create_product,
    authenticated_headers,
    sale_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    product = create_product(business)

    response = client.post(
        "/api/v1/sales",
        headers=authenticated_headers(user, business),
        json=sale_data(product),
    )

    assert response.status_code == 201
    assert response.json()["sale_number"] is not None
    assert response.json()["status"] == "Draft"
    assert len(response.json()["items"]) == 1


def test_business_member_can_list_sales(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_sale_record(business, user)

    response = client.get(
        "/api/v1/sales",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["pages"] == 1
    assert len(data["items"]) == 1


def test_sales_listing_supports_pagination(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    for _ in range(5):
        create_sale_record(business, user)

    first_response = client.get(
        "/api/v1/sales?page=1&page_size=2",
        headers=authenticated_headers(user, business),
    )

    second_response = client.get(
        "/api/v1/sales?page=2&page_size=2",
        headers=authenticated_headers(user, business),
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["total"] == 5
    assert first_data["page"] == 1
    assert first_data["page_size"] == 2
    assert first_data["pages"] == 3
    assert len(first_data["items"]) == 2

    assert second_data["total"] == 5
    assert second_data["page"] == 2
    assert second_data["page_size"] == 2
    assert second_data["pages"] == 3
    assert len(second_data["items"]) == 2

    first_page_ids = {
        sale["id"] for sale in first_data["items"]
    }

    second_page_ids = {
        sale["id"] for sale in second_data["items"]
    }

    assert first_page_ids.isdisjoint(second_page_ids)


def test_sales_listing_rejects_invalid_page(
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
        "/api/v1/sales?page=0",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 422


def test_sales_listing_rejects_page_size_above_maximum(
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
        "/api/v1/sales?page_size=101",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 422


def test_business_member_can_retrieve_sale(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    sale, _, _ = create_sale_record(business, user)

    response = client.get(
        f"/api/v1/sales/{sale.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(sale.id)
    assert len(response.json()["items"]) == 1


# ---------------------------------------------------------------------
# Sale modification and deletion
# ---------------------------------------------------------------------


def test_owner_can_update_draft_sale(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    sale, _, _ = create_sale_record(business, user)

    response = client.patch(
        f"/api/v1/sales/{sale.id}",
        headers=authenticated_headers(user, business),
        json={"discount_amount": "50.00"},
    )

    assert response.status_code == 200
    assert Decimal(response.json()["discount_amount"]) == Decimal("50.00")


def test_owner_can_delete_draft_sale(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    sale, _, _ = create_sale_record(business, user)

    response = client.delete(
        f"/api/v1/sales/{sale.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code in (200, 204)

    follow_up = client.get(
        f"/api/v1/sales/{sale.id}",
        headers=authenticated_headers(user, business),
    )

    assert follow_up.status_code == 404


# ---------------------------------------------------------------------
# Staff permissions and sale completion
# ---------------------------------------------------------------------


def test_staff_can_create_sale(
    client,
    create_user,
    create_business,
    create_membership,
    create_product,
    authenticated_headers,
    sale_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    product = create_product(business)

    response = client.post(
        "/api/v1/sales",
        headers=authenticated_headers(user, business),
        json=sale_data(product),
    )

    assert response.status_code == 201


def test_staff_can_complete_sale(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    create_inventory,
    authenticated_headers,
    db_session,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    sale, _, product = create_sale_record(business, user)

    create_inventory(
        business,
        product,
        quantity=Decimal("10.000"),
    )

    response = client.post(
        f"/api/v1/sales/{sale.id}/complete",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Completed"

    db_session.expire_all()

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert inventory.quantity_on_hand == Decimal("9.000")

    movement = db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
        reference_type="sale",
        reference_id=sale.id,
    ).one()

    assert movement.movement_type == "OUT"
    assert movement.quantity == Decimal("1.000")


def test_staff_can_record_sale_payment(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    sale, _, _ = create_sale_record(
        business,
        user,
        status="Completed",
    )

    response = client.post(
        f"/api/v1/sales/{sale.id}/payments",
        headers=authenticated_headers(user, business),
        json={
            "amount": "850.00",
            "payment_method": "Cash",
        },
    )

    assert response.status_code == 200
    assert response.json()["payment_status"] == "Paid"
    assert len(response.json()["payments"]) == 1


@pytest.mark.parametrize("method", ["patch", "delete"])
def test_staff_cannot_modify_or_delete_draft_sales(
    method,
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    sale, _, _ = create_sale_record(business, user)

    if method == "patch":
        response = client.patch(
            f"/api/v1/sales/{sale.id}",
            headers=authenticated_headers(user, business),
            json={"discount_amount": "20.00"},
        )
    else:
        response = client.delete(
            f"/api/v1/sales/{sale.id}",
            headers=authenticated_headers(user, business),
        )

    assert response.status_code == 403


# ---------------------------------------------------------------------
# Multi-business isolation
# ---------------------------------------------------------------------


def test_business_cannot_access_another_business_sale(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    owner = create_user()
    business_one = create_business()
    create_membership(owner, business_one)

    sale, _, _ = create_sale_record(business_one, owner)

    another_user = create_user()
    business_two = create_business()
    create_membership(another_user, business_two)

    response = client.get(
        f"/api/v1/sales/{sale.id}",
        headers=authenticated_headers(another_user, business_two),
    )

    assert response.status_code == 404


def test_sale_listing_is_business_scoped(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user_one = create_user()
    business_one = create_business()
    create_membership(user_one, business_one)

    create_sale_record(business_one, user_one)

    user_two = create_user()
    business_two = create_business()
    create_membership(user_two, business_two)

    response = client.get(
        "/api/v1/sales",
        headers=authenticated_headers(user_two, business_two),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["items"] == []
    assert data["total"] == 0
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["pages"] == 0


# ---------------------------------------------------------------------
# Validation and error handling
# ---------------------------------------------------------------------


def test_nonexistent_sale_returns_404(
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
        f"/api/v1/sales/{uuid.uuid4()}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_duplicate_sale_number_returns_409(
    client,
    create_user,
    create_business,
    create_membership,
    create_product,
    create_sale_record,
    authenticated_headers,
    sale_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    sale_number = f"SALE-{uuid.uuid4().hex[:10]}"

    create_sale_record(
        business,
        user,
        sale_number=sale_number,
    )

    product = create_product(business)

    response = client.post(
        "/api/v1/sales",
        headers=authenticated_headers(user, business),
        json=sale_data(product, sale_number=sale_number),
    )

    assert response.status_code == 409


def test_sale_creation_rejects_product_from_another_business(
    client,
    create_user,
    create_business,
    create_membership,
    create_product,
    authenticated_headers,
    sale_data,
):
    user_one = create_user()
    business_one = create_business()
    create_membership(user_one, business_one)

    user_two = create_user()
    business_two = create_business()
    create_membership(user_two, business_two)

    foreign_product = create_product(business_two)

    response = client.post(
        "/api/v1/sales",
        headers=authenticated_headers(user_one, business_one),
        json=sale_data(foreign_product),
    )

    assert response.status_code == 404


def test_sale_creation_rejects_invalid_data(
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
        "/api/v1/sales",
        headers=authenticated_headers(user, business),
        json={
            "sale_number": "",
            "items": [],
        },
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------
# Inventory and transaction safety
# ---------------------------------------------------------------------


def test_sale_completion_fails_when_stock_is_insufficient(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    create_sale_record,
    create_inventory,
    db_session,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    sale, _, product = create_sale_record(business, user)

    create_inventory(
        business,
        product,
        quantity=Decimal("0.000"),
    )

    # Persist setup inside the outer test transaction.
    # The outer transaction is still rolled back at teardown.
    db_session.commit()

    response = client.post(
        f"/api/v1/sales/{sale.id}/complete",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 409

    db_session.expire_all()

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert inventory.quantity_on_hand == Decimal("0.000")

    refreshed_sale = db_session.get(Sale, sale.id)

    assert refreshed_sale.status == "Draft"


# ---------------------------------------------------------------------
# Payment validation
# ---------------------------------------------------------------------


def test_draft_sale_cannot_receive_payment(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    sale, _, _ = create_sale_record(business, user)

    response = client.post(
        f"/api/v1/sales/{sale.id}/payments",
        headers=authenticated_headers(user, business),
        json={
            "amount": "100.00",
            "payment_method": "Cash",
        },
    )

    assert response.status_code == 409


def test_sale_payment_cannot_exceed_outstanding_balance(
    client,
    create_user,
    create_business,
    create_membership,
    create_sale_record,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    sale, _, _ = create_sale_record(
        business,
        user,
        status="Completed",
    )

    response = client.post(
        f"/api/v1/sales/{sale.id}/payments",
        headers=authenticated_headers(user, business),
        json={
            "amount": "900.00",
            "payment_method": "Cash",
        },
    )

    assert response.status_code == 409


# ---------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------


def test_sales_endpoints_require_authentication(
    client,
):
    response = client.get("/api/v1/sales")

    assert response.status_code == 401
