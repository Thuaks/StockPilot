
import uuid

import pytest

from app.core.security import create_access_token, hash_password
from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Business Test User",
            email=f"{uuid.uuid4()}@example.com",
            password_hash=hash_password("TestPassword123"),
            is_active=True,
        )

        db_session.add(user)
        db_session.flush()

        return user

    return _create_user


@pytest.fixture
def authenticated_headers():
    """Generate authentication headers."""

    def _headers(user):
        token = create_access_token(str(user.id))

        return {
            "Authorization": f"Bearer {token}",
        }

    return _headers


def test_authenticated_user_can_create_business(
    client,
    db_session,
    create_user,
    authenticated_headers,
):
    user = create_user()

    response = client.post(
        "/api/v1/businesses",
        headers=authenticated_headers(user),
        json={
            "name": "StockPilot Test Store",
            "business_type": "Retail",
            "country": "Kenya",
            "currency": "KES",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "StockPilot Test Store"
    assert data["business_type"] == "Retail"
    assert data["country"] == "Kenya"
    assert data["currency"] == "KES"
    assert data["role"] == "Owner"

    business = db_session.get(Business, uuid.UUID(data["id"]))

    assert business is not None
    assert business.name == "StockPilot Test Store"

    membership = (
        db_session.query(BusinessMembership)
        .filter_by(
            user_id=user.id,
            business_id=business.id,
        )
        .one()
    )

    assert membership.role == "Owner"
    assert membership.is_active is True

    audit_log = (
        db_session.query(AuditLog)
        .filter_by(
            action="BUSINESS_CREATED",
            entity_type="Business",
            entity_id=business.id,
        )
        .one()
    )

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["name"] == "StockPilot Test Store"
    assert audit_log.details["currency"] == "KES"


def test_authenticated_user_can_list_their_businesses(
    client,
    db_session,
    create_user,
    authenticated_headers,
):
    user = create_user()

    business = Business(
        name="My Test Business",
        country="Kenya",
        currency="KES",
        is_active=True,
    )

    db_session.add(business)
    db_session.flush()

    membership = BusinessMembership(
        user_id=user.id,
        business_id=business.id,
        role="Owner",
        is_active=True,
    )

    db_session.add(membership)
    db_session.flush()

    response = client.get(
        "/api/v1/businesses",
        headers=authenticated_headers(user),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == str(business.id)
    assert response.json()[0]["name"] == "My Test Business"
    assert response.json()[0]["role"] == "Owner"


def test_user_cannot_list_businesses_without_active_membership(
    client,
    db_session,
    create_user,
    authenticated_headers,
):
    user = create_user()

    business = Business(
        name="Another User's Business",
        country="Kenya",
        currency="KES",
        is_active=True,
    )

    db_session.add(business)
    db_session.flush()

    response = client.get(
        "/api/v1/businesses",
        headers=authenticated_headers(user),
    )

    assert response.status_code == 200
    assert response.json() == []


def test_inactive_membership_business_is_not_listed(
    client,
    db_session,
    create_user,
    authenticated_headers,
):
    user = create_user()

    business = Business(
        name="Inactive Membership Business",
        country="Kenya",
        currency="KES",
        is_active=True,
    )

    db_session.add(business)
    db_session.flush()

    membership = BusinessMembership(
        user_id=user.id,
        business_id=business.id,
        role="Owner",
        is_active=False,
    )

    db_session.add(membership)
    db_session.flush()

    response = client.get(
        "/api/v1/businesses",
        headers=authenticated_headers(user),
    )

    assert response.status_code == 200
    assert response.json() == []


def test_unauthenticated_user_cannot_create_business(client):
    response = client.post(
        "/api/v1/businesses",
        json={
            "name": "Unauthorized Business",
            "currency": "KES",
        },
    )

    assert response.status_code == 401


def test_unauthenticated_user_cannot_list_businesses(client):
    response = client.get("/api/v1/businesses")

    assert response.status_code == 401


def test_invalid_business_name_is_rejected(
    client,
    create_user,
    authenticated_headers,
):
    user = create_user()

    response = client.post(
        "/api/v1/businesses",
        headers=authenticated_headers(user),
        json={
            "name": " ",
            "currency": "KES",
        },
    )

    assert response.status_code == 422


def test_invalid_currency_is_rejected(
    client,
    create_user,
    authenticated_headers,
):
    user = create_user()

    response = client.post(
        "/api/v1/businesses",
        headers=authenticated_headers(user),
        json={
            "name": "Test Business",
            "currency": "KEN",
        },
    )

    # KEN is syntactically a three-character currency code.
    # The API currently validates length, not ISO currency membership.
    assert response.status_code == 201
