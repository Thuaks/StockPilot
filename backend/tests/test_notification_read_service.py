
import uuid
from decimal import Decimal

import pytest

from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.notification import Notification, NotificationRead
from app.models.user import User
from app.services.notification import (
    NotificationNotFoundError,
    get_notifications,
    get_unread_notification_count,
    mark_all_notifications_as_read,
    mark_notification_as_read,
)
from app.services.product import create_product


@pytest.fixture
def notification_read_context(db_session):
    """Create members, products and notifications for read tests."""

    user = User(
        full_name="Notification Reader",
        email=f"{uuid.uuid4()}@stockpilot.test",
        password_hash="test-password-hash",
        is_active=True,
    )

    other_user = User(
        full_name="Other Notification Reader",
        email=f"{uuid.uuid4()}@stockpilot.test",
        password_hash="test-password-hash",
        is_active=True,
    )

    business = Business(
        name=f"Notification Read Business {uuid.uuid4()}",
        business_type="Retail",
        country="Kenya",
        currency="KES",
        is_active=True,
    )

    db_session.add_all([user, other_user, business])
    db_session.flush()

    db_session.add_all(
        [
            BusinessMembership(
                user_id=user.id,
                business_id=business.id,
                role="Owner",
                is_active=True,
            ),
            BusinessMembership(
                user_id=other_user.id,
                business_id=business.id,
                role="Staff",
                is_active=True,
            ),
        ]
    )
    db_session.flush()

    products = []

    for index in range(3):
        product = create_product(
            db_session,
            business.id,
            {
                "name": f"Notification Product {index}",
                "sku": f"NP-{uuid.uuid4().hex[:8].upper()}",
                "description": "Notification test product",
                "unit_of_measure": "piece",
                "cost_price": Decimal("100.00"),
                "selling_price": Decimal("150.00"),
                "reorder_level": Decimal("5.000"),
                "is_active": True,
                "category_id": None,
            },
            actor_user_id=user.id,
        )

        products.append(product)

    notifications = [
        Notification(
            business_id=business.id,
            product_id=products[index].id,
            type="LOW_STOCK",
            title=f"Low stock {index}",
            message=f"Product {index} is running low.",
            status="ACTIVE",
        )
        for index in range(3)
    ]

    db_session.add_all(notifications)
    db_session.flush()

    notifications[2].status = "RESOLVED"
    db_session.flush()

    return {
        "user": user,
        "other_user": other_user,
        "business": business,
        "products": products,
        "notifications": notifications,
    }


def test_get_notifications_returns_read_status_per_user(
    db_session,
    notification_read_context,
):
    context = notification_read_context
    user = context["user"]
    business = context["business"]
    notifications = context["notifications"]

    db_session.add(
        NotificationRead(
            business_id=business.id,
            notification_id=notifications[0].id,
            user_id=user.id,
        )
    )
    db_session.flush()

    result = get_notifications(
        db_session,
        business.id,
        user.id,
    )

    assert result.total == 3
    assert result.page == 1
    assert result.page_size == 20
    assert len(result.items) == 3

    items_by_id = {item.id: item for item in result.items}

    assert items_by_id[notifications[0].id].is_read is True
    assert items_by_id[notifications[0].id].read_at is not None

    assert items_by_id[notifications[1].id].is_read is False
    assert items_by_id[notifications[1].id].read_at is None


def test_get_notifications_filters_by_status(
    db_session,
    notification_read_context,
):
    context = notification_read_context

    result = get_notifications(
        db_session,
        context["business"].id,
        context["user"].id,
        status="ACTIVE",
    )

    assert result.total == 2
    assert all(item.status == "ACTIVE" for item in result.items)


def test_get_notifications_filters_unread_for_current_user(
    db_session,
    notification_read_context,
):
    context = notification_read_context
    notifications = context["notifications"]

    db_session.add(
        NotificationRead(
            business_id=context["business"].id,
            notification_id=notifications[0].id,
            user_id=context["user"].id,
        )
    )
    db_session.flush()

    result = get_notifications(
        db_session,
        context["business"].id,
        context["user"].id,
        unread_only=True,
    )

    assert result.total == 2
    assert all(item.is_read is False for item in result.items)


def test_unread_count_is_specific_to_user_and_active_notifications(
    db_session,
    notification_read_context,
):
    context = notification_read_context
    notifications = context["notifications"]

    db_session.add(
        NotificationRead(
            business_id=context["business"].id,
            notification_id=notifications[0].id,
            user_id=context["user"].id,
        )
    )
    db_session.flush()

    assert get_unread_notification_count(
        db_session,
        context["business"].id,
        context["user"].id,
    ) == 1

    assert get_unread_notification_count(
        db_session,
        context["business"].id,
        context["other_user"].id,
    ) == 2


def test_mark_notification_as_read_is_idempotent(
    db_session,
    notification_read_context,
):
    context = notification_read_context
    notification = context["notifications"][0]

    mark_notification_as_read(
        db_session,
        context["business"].id,
        notification.id,
        context["user"].id,
    )

    mark_notification_as_read(
        db_session,
        context["business"].id,
        notification.id,
        context["user"].id,
    )

    records = (
        db_session.query(NotificationRead)
        .filter(
            NotificationRead.business_id == context["business"].id,
            NotificationRead.notification_id == notification.id,
            NotificationRead.user_id == context["user"].id,
        )
        .all()
    )

    assert len(records) == 1


def test_mark_notification_as_read_allows_resolved_notification(
    db_session,
    notification_read_context,
):
    context = notification_read_context
    notification = context["notifications"][2]

    mark_notification_as_read(
        db_session,
        context["business"].id,
        notification.id,
        context["user"].id,
    )

    record = db_session.query(NotificationRead).filter_by(
        business_id=context["business"].id,
        notification_id=notification.id,
        user_id=context["user"].id,
    ).one()

    assert record.notification_id == notification.id


def test_mark_notification_as_read_rejects_other_business(
    db_session,
    notification_read_context,
):
    context = notification_read_context

    other_business = Business(
        name=f"Other Business {uuid.uuid4()}",
        business_type="Retail",
        country="Kenya",
        currency="KES",
        is_active=True,
    )

    db_session.add(other_business)
    db_session.flush()

    with pytest.raises(NotificationNotFoundError):
        mark_notification_as_read(
            db_session,
            other_business.id,
            context["notifications"][0].id,
            context["user"].id,
        )


def test_mark_all_notifications_as_read_marks_active_unread_only(
    db_session,
    notification_read_context,
):
    context = notification_read_context
    notifications = context["notifications"]

    db_session.add(
        NotificationRead(
            business_id=context["business"].id,
            notification_id=notifications[0].id,
            user_id=context["user"].id,
        )
    )
    db_session.flush()

    updated_count = mark_all_notifications_as_read(
        db_session,
        context["business"].id,
        context["user"].id,
    )

    assert updated_count == 1

    assert get_unread_notification_count(
        db_session,
        context["business"].id,
        context["user"].id,
    ) == 0

    resolved_read = db_session.query(NotificationRead).filter_by(
        business_id=context["business"].id,
        notification_id=notifications[2].id,
        user_id=context["user"].id,
    ).first()

    assert resolved_read is None


def test_mark_all_notifications_as_read_is_idempotent(
    db_session,
    notification_read_context,
):
    context = notification_read_context

    first_count = mark_all_notifications_as_read(
        db_session,
        context["business"].id,
        context["user"].id,
    )

    second_count = mark_all_notifications_as_read(
        db_session,
        context["business"].id,
        context["user"].id,
    )

    assert first_count == 2
    assert second_count == 0
