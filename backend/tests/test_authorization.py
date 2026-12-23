
import uuid

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_current_business,
    require_roles,
)
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.user import User


@pytest.fixture
def authorization_client(db_session):
    """Create an isolated API client for authorization tests."""

    test_app = FastAPI()

    def override_get_db():
        yield db_session

    test_app.dependency_overrides[get_db] = override_get_db

    @test_app.get("/protected/business")
    def protected_business(
        business: Business = Depends(get_current_business),
    ):
        return {
            "business_id": str(business.id),
            "business_name": business.name,
        }

    with TestClient(test_app) as test_client:
        yield test_client


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Test User",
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

    def _create_business(is_active=True):
        business = Business(
            name="Test Business",
            business_type="Retail",
            country="Kenya",
            currency="KES",
            is_active=is_active,
        )

        db_session.add(business)
        db_session.flush()

        return business

    return _create_business


@pytest.fixture
def create_membership(db_session):
    """Create a user membership in a business."""

    def _create_membership(user, business, is_active=True):
        membership = BusinessMembership(
            user_id=user.id,
            business_id=business.id,
            role="Owner",
            is_active=is_active,
        )

        db_session.add(membership)
        db_session.flush()

        return membership

    return _create_membership


def authenticated_headers(user, business):
    """Build authentication and business context headers."""

    token = create_access_token(str(user.id))

    return {
        "Authorization": f"Bearer {token}",
        "X-Business-ID": str(business.id),
    }


def test_business_member_can_access_business(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = authorization_client.get(
        "/protected/business",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["business_id"] == str(business.id)
    assert response.json()["business_name"] == business.name


def test_user_cannot_access_another_business(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    response = authorization_client.get(
        "/protected/business",
        headers=authenticated_headers(user, another_business),
    )

    assert response.status_code == 403


def test_inactive_membership_is_rejected(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, is_active=False)

    response = authorization_client.get(
        "/protected/business",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403


def test_inactive_business_is_rejected(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business(is_active=False)
    create_membership(user, business)

    response = authorization_client.get(
        "/protected/business",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403


def test_missing_business_header_is_rejected(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    token = create_access_token(str(user.id))

    response = authorization_client.get(
        "/protected/business",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 422


def test_owner_can_access_management_endpoint(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    test_app = authorization_client.app

    @test_app.get("/management/owner-only")
    def owner_only(
        membership=Depends(require_roles("Owner")),
    ):
        return {"role": membership.role}

    response = authorization_client.get(
        "/management/owner-only",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "Owner"


def test_staff_cannot_access_management_endpoint(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business()

    membership = create_membership(user, business)
    membership.role = "Staff"

    test_app = authorization_client.app

    @test_app.get("/management/restricted")
    def restricted(
        membership=Depends(require_roles("Owner", "Manager")),
    ):
        return {"message": "Access granted"}

    response = authorization_client.get(
        "/management/restricted",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403


def test_staff_can_access_permitted_endpoint(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business()

    membership = create_membership(user, business)
    membership.role = "Staff"

    test_app = authorization_client.app

    @test_app.get("/operations/allowed")
    def allowed(
        membership=Depends(
            require_roles("Owner", "Manager", "Staff")
        ),
    ):
        return {"role": membership.role}

    response = authorization_client.get(
        "/operations/allowed",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "Staff"
def test_inactive_business_is_rejected_by_membership_dependency(
    authorization_client,
    create_user,
    create_business,
    create_membership,
):
    user = create_user()
    business = create_business(is_active=False)
    create_membership(user, business)

    test_app = authorization_client.app

    @test_app.get("/protected/membership")
    def protected_membership(
        membership=Depends(require_roles("Owner")),
    ):
        return {"message": "Access granted"}

    response = authorization_client.get(
        "/protected/membership",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403