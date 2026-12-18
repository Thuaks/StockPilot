
import uuid

import pytest

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.customer import Customer
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Customer Test User",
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
            name=f"Customer Test Business {uuid.uuid4()}",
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


def test_owner_can_create_customer(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    customer_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/customers",
        headers=authenticated_headers(user, business),
        json=customer_data(),
    )

    assert response.status_code == 201
    assert response.json()["name"] == "John Kamau"
    assert response.json()["email"] == "john@example.com"
    assert response.json()["business_id"] == str(business.id)


def test_business_member_can_list_customers(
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

    customer = Customer(
        business_id=business.id,
        name="Mary Wanjiku",
    )

    db_session.add(customer)
    db_session.flush()

    response = client.get(
        "/api/v1/customers",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Mary Wanjiku"


def test_business_member_can_retrieve_customer(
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

    customer = Customer(
        business_id=business.id,
        name="Peter Mwangi",
    )

    db_session.add(customer)
    db_session.flush()

    response = client.get(
        f"/api/v1/customers/{customer.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Peter Mwangi"


def test_owner_can_update_customer(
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

    customer = Customer(
        business_id=business.id,
        name="Old Customer Name",
    )

    db_session.add(customer)
    db_session.flush()

    response = client.patch(
        f"/api/v1/customers/{customer.id}",
        headers=authenticated_headers(user, business),
        json={
            "name": "Updated Customer Name",
            "phone": "+254700000000",
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Customer Name"
    assert response.json()["phone"] == "+254700000000"


def test_owner_can_delete_customer(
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

    customer = Customer(
        business_id=business.id,
        name="Temporary Customer",
    )

    db_session.add(customer)
    db_session.flush()

    customer_id = customer.id

    response = client.delete(
        f"/api/v1/customers/{customer_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    deleted_customer = db_session.get(Customer, customer_id)
    assert deleted_customer is None


def test_manager_can_create_customer(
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
        "/api/v1/customers",
        headers=authenticated_headers(user, business),
        json={"name": "Manager Customer"},
    )

    assert response.status_code == 201


def test_staff_can_view_but_cannot_create_customers(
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
        "/api/v1/customers",
        headers=headers,
    )

    create_response = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"name": "Restricted Customer"},
    )

    assert list_response.status_code == 200
    assert create_response.status_code == 403


def test_staff_cannot_update_customer(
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

    customer = Customer(
        business_id=business.id,
        name="Staff Restricted Customer",
    )

    db_session.add(customer)
    db_session.flush()

    response = client.patch(
        f"/api/v1/customers/{customer.id}",
        headers=authenticated_headers(user, business),
        json={"name": "Unauthorized Update"},
    )

    assert response.status_code == 403


def test_staff_cannot_delete_customer(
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

    customer = Customer(
        business_id=business.id,
        name="Staff Restricted Customer",
    )

    db_session.add(customer)
    db_session.flush()

    response = client.delete(
        f"/api/v1/customers/{customer.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403


def test_business_cannot_access_another_business_customer(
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

    customer = Customer(
        business_id=another_business.id,
        name="Private Customer",
    )

    db_session.add(customer)
    db_session.flush()

    response = client.get(
        f"/api/v1/customers/{customer.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_nonexistent_customer_returns_404(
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
        f"/api/v1/customers/{uuid.uuid4()}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_customer_creation_rejects_invalid_email(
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
        "/api/v1/customers",
        headers=authenticated_headers(user, business),
        json={
            "name": "Invalid Customer",
            "email": "not-an-email",
        },
    )

    assert response.status_code == 422


def test_customer_creation_requires_name(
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
        "/api/v1/customers",
        headers=authenticated_headers(user, business),
        json={
            "email": "john@example.com",
        },
    )

    assert response.status_code == 422


def test_customer_endpoints_require_authentication(
    client,
    create_business,
):
    business = create_business()

    response = client.get(
        "/api/v1/customers",
        headers={"X-Business-ID": str(business.id)},
    )

    assert response.status_code == 401
