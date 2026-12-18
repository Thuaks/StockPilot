
import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.purchase import Purchase
from app.models.supplier import Supplier
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Supplier Test User",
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
            name=f"Supplier Test Business {uuid.uuid4()}",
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


def test_owner_can_create_supplier(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    supplier_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/suppliers",
        headers=authenticated_headers(user, business),
        json=supplier_data(),
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Nairobi Electronics Ltd"
    assert response.json()["email"] == "sales@example.com"
    assert response.json()["business_id"] == str(business.id)


def test_business_member_can_list_suppliers(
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

    supplier = Supplier(
        business_id=business.id,
        name="Local Wholesaler",
    )

    db_session.add(supplier)
    db_session.flush()

    response = client.get(
        "/api/v1/suppliers",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Local Wholesaler"


def test_business_member_can_retrieve_supplier(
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

    supplier = Supplier(
        business_id=business.id,
        name="Electronics Distributor",
    )

    db_session.add(supplier)
    db_session.flush()

    response = client.get(
        f"/api/v1/suppliers/{supplier.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Electronics Distributor"


def test_owner_can_update_supplier(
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

    supplier = Supplier(
        business_id=business.id,
        name="Old Supplier Name",
    )

    db_session.add(supplier)
    db_session.flush()

    response = client.patch(
        f"/api/v1/suppliers/{supplier.id}",
        headers=authenticated_headers(user, business),
        json={
            "name": "Updated Supplier Name",
            "phone": "+254700000000",
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Supplier Name"
    assert response.json()["phone"] == "+254700000000"


def test_owner_can_delete_supplier(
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

    supplier = Supplier(
        business_id=business.id,
        name="Temporary Supplier",
    )

    db_session.add(supplier)
    db_session.flush()

    supplier_id = supplier.id

    response = client.delete(
        f"/api/v1/suppliers/{supplier_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    deleted_supplier = db_session.get(Supplier, supplier_id)
    assert deleted_supplier is None


def test_manager_can_create_supplier(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Manager")

    response = client.post(
        "/api/v1/suppliers",
        headers=authenticated_headers(user, business),
        json={"name": "Manager Supplier"},
    )

    assert response.status_code == 201


def test_staff_can_view_but_cannot_create_suppliers(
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
        "/api/v1/suppliers",
        headers=headers,
    )

    create_response = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "Restricted Supplier"},
    )

    assert list_response.status_code == 200
    assert create_response.status_code == 403


def test_staff_cannot_update_supplier(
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

    supplier = Supplier(
        business_id=business.id,
        name="Staff Restricted Supplier",
    )

    db_session.add(supplier)
    db_session.flush()

    response = client.patch(
        f"/api/v1/suppliers/{supplier.id}",
        headers=authenticated_headers(user, business),
        json={"name": "Unauthorized Update"},
    )

    assert response.status_code == 403


def test_staff_cannot_delete_supplier(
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

    supplier = Supplier(
        business_id=business.id,
        name="Staff Restricted Supplier",
    )

    db_session.add(supplier)
    db_session.flush()

    response = client.delete(
        f"/api/v1/suppliers/{supplier.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403


def test_business_cannot_access_another_business_supplier(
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

    supplier = Supplier(
        business_id=another_business.id,
        name="Private Supplier",
    )

    db_session.add(supplier)
    db_session.flush()

    response = client.get(
        f"/api/v1/suppliers/{supplier.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_nonexistent_supplier_returns_404(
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
        f"/api/v1/suppliers/{uuid.uuid4()}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_supplier_with_purchase_history_cannot_be_deleted(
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

    supplier = Supplier(
        business_id=business.id,
        name="Purchase History Supplier",
    )

    db_session.add(supplier)
    db_session.flush()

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
    db_session.flush()

    supplier_id = supplier.id

    response = client.delete(
        f"/api/v1/suppliers/{supplier_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 409

    db_session.expire_all()

    preserved_supplier = db_session.get(
        Supplier,
        supplier_id,
    )

    assert preserved_supplier is not None


def test_supplier_creation_rejects_invalid_email(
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
        "/api/v1/suppliers",
        headers=authenticated_headers(user, business),
        json={
            "name": "Invalid Supplier",
            "email": "not-an-email",
        },
    )

    assert response.status_code == 422


def test_supplier_creation_requires_name(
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
        "/api/v1/suppliers",
        headers=authenticated_headers(user, business),
        json={
            "email": "sales@example.com",
        },
    )

    assert response.status_code == 422


def test_supplier_endpoints_require_authentication(
    client,
    create_business,
):
    business = create_business()

    response = client.get(
        "/api/v1/suppliers",
        headers={"X-Business-ID": str(business.id)},
    )

    assert response.status_code == 401
