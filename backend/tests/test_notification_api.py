import uuid
from decimal import Decimal
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.notification import Notification, NotificationRead
from app.models.product import Product
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    def _create_user():
        user = User(
            full_name="Notification API User",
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
            name=f"Notification API Business {uuid.uuid4()}",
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
        token = create_access_token(str(user.id))
        return {
            "Authorization": f"Bearer {token}",
            "X-Business-ID": str(business.id),
        }

    return _headers


@pytest.fixture
def create_product(db_session):
    def _create_product(business):
        product = Product(
            business_id=business.id,
            name="Wireless Mouse",
            sku=f"WM-{uuid.uuid4().hex[:8].upper()}",
            description="Wireless optical mouse",
            unit_of_measure="piece",
            cost_price=Decimal("500.00"),
            selling_price=Decimal("850.00"),
            reorder_level=Decimal("5.000"),
            is_active=True,
        )
        db_session.add(product)
        db_session.flush()
        return product

    return _create_product


@pytest.fixture
def create_notification(db_session, create_product):
    def _create_notification(business, status="ACTIVE"):
        product = create_product(business)

        notification = Notification(
            business_id=business.id,
            product_id=product.id,
            type="LOW_STOCK",
            title=f"Low stock: {product.name}",
            message=f"{product.name} is running low.",
            status=status,
        )

        db_session.add(notification)
        db_session.flush()

        return notification

    return _create_notification


def test_staff_can_list_notifications(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")
    create_notification(business)

    response = client.get(
        "/api/v1/notifications",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["is_read"] is False


def test_notifications_can_be_filtered_by_status(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_notification(business, status="ACTIVE")
    create_notification(business, status="RESOLVED")

    response = client.get(
        "/api/v1/notifications?status=RESOLVED",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["status"] == "RESOLVED"


def test_invalid_notification_status_returns_422(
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
        "/api/v1/notifications?status=INVALID",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 422


def test_unread_count_is_specific_to_authenticated_member(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    owner = create_user()
    staff = create_user()
    business = create_business()

    create_membership(owner, business, role="Owner")
    create_membership(staff, business, role="Staff")

    notification = create_notification(business)

    response = client.patch(
        f"/api/v1/notifications/{notification.id}/read",
        headers=authenticated_headers(owner, business),
    )
    assert response.status_code == 200

    owner_response = client.get(
        "/api/v1/notifications/unread-count",
        headers=authenticated_headers(owner, business),
    )
    staff_response = client.get(
        "/api/v1/notifications/unread-count",
        headers=authenticated_headers(staff, business),
    )

    assert owner_response.status_code == 200
    assert owner_response.json()["unread_count"] == 0
    assert staff_response.status_code == 200
    assert staff_response.json()["unread_count"] == 1


def test_member_can_mark_notification_as_read(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)
    notification = create_notification(business)

    response = client.patch(
        f"/api/v1/notifications/{notification.id}/read",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Notification marked as read."

    unread_response = client.get(
        "/api/v1/notifications/unread-count",
        headers=authenticated_headers(user, business),
    )

    assert unread_response.json()["unread_count"] == 0


def test_marking_notification_as_read_is_idempotent(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)
    notification = create_notification(business)

    headers = authenticated_headers(user, business)
    url = f"/api/v1/notifications/{notification.id}/read"

    first_response = client.patch(url, headers=headers)
    second_response = client.patch(url, headers=headers)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    read_records = (
        db_session.query(NotificationRead)
        .filter(
            NotificationRead.business_id == business.id,
            NotificationRead.notification_id == notification.id,
            NotificationRead.user_id == user.id,
        )
        .all()
    )

    assert len(read_records) == 1


def test_member_cannot_mark_another_business_notification_as_read(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    own_business = create_business()
    other_business = create_business()

    create_membership(user, own_business)
    other_notification = create_notification(other_business)

    response = client.patch(
        f"/api/v1/notifications/{other_notification.id}/read",
        headers=authenticated_headers(user, own_business),
    )

    assert response.status_code == 404


def test_member_can_mark_all_active_notifications_as_read(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_notification(business, status="ACTIVE")
    create_notification(business, status="ACTIVE")
    create_notification(business, status="RESOLVED")

    response = client.patch(
        "/api/v1/notifications/read-all",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["updated_count"] == 2

    unread_response = client.get(
        "/api/v1/notifications/unread-count",
        headers=authenticated_headers(user, business),
    )

    assert unread_response.json()["unread_count"] == 0


def test_mark_all_notifications_read_is_idempotent(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_notification(business)
    headers = authenticated_headers(user, business)

    first_response = client.patch(
        "/api/v1/notifications/read-all",
        headers=headers,
    )
    second_response = client.patch(
        "/api/v1/notifications/read-all",
        headers=headers,
    )

    assert first_response.status_code == 200
    assert first_response.json()["updated_count"] == 1

    assert second_response.status_code == 200
    assert second_response.json()["updated_count"] == 0


def test_unread_only_filter_returns_only_unread_notifications(
    client,
    create_user,
    create_business,
    create_membership,
    create_notification,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    read_notification = create_notification(business)
    unread_notification = create_notification(business)

    headers = authenticated_headers(user, business)

    mark_response = client.patch(
        f"/api/v1/notifications/{read_notification.id}/read",
        headers=headers,
    )
    assert mark_response.status_code == 200

    response = client.get(
        "/api/v1/notifications?unread_only=true",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == str(unread_notification.id)


def test_notifications_require_business_membership(
    client,
    create_user,
    create_business,
    authenticated_headers,
):
    user = create_user()
    business = create_business()

    response = client.get(
        "/api/v1/notifications",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403