
from decimal import Decimal
import uuid

import pytest

from app.models.business import Business
from app.models.notification import Notification
from app.models.user import User
from app.services.inventory import stock_in, stock_out
from app.services.notification import (
    resolve_active_stock_notification,
    sync_stock_notification,
)
from app.services.product import (
    create_product,
    deactivate_product,
    update_product,
)


@pytest.fixture
def notification_context(db_session):
    """Create a user, business and product for notification tests."""

    user = User(
        full_name="Notification Test User",
        email=f"{uuid.uuid4()}@stockpilot.test",
        password_hash="test-password-hash",
        is_active=True,
    )

    business = Business(
        name=f"Notification Test Business {uuid.uuid4()}",
        business_type="Retail",
        country="Kenya",
        currency="KES",
        is_active=True,
    )

    db_session.add_all([user, business])
    db_session.flush()

    product = create_product(
        db_session,
        business.id,
        {
            "name": "Wireless Mouse",
            "sku": f"WM-{uuid.uuid4().hex[:8].upper()}",
            "description": "Wireless computer mouse",
            "unit_of_measure": "piece",
            "cost_price": Decimal("500.00"),
            "selling_price": Decimal("850.00"),
            "reorder_level": Decimal("5.000"),
            "is_active": True,
            "category_id": None,
        },
        actor_user_id=user.id,
    )

    return {
        "user": user,
        "business": business,
        "product": product,
    }


def get_product_notifications(db_session, product_id):
    return (
        db_session.query(Notification)
        .filter(Notification.product_id == product_id)
        .order_by(Notification.created_at.asc())
        .all()
    )


def test_stock_in_creates_low_stock_notification(
    db_session,
    notification_context,
):
    business = notification_context["business"]
    user = notification_context["user"]
    product = notification_context["product"]

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("3.000"),
        Decimal("500.00"),
        user.id,
    )

    notifications = get_product_notifications(
        db_session,
        product.id,
    )

    assert len(notifications) == 1

    notification = notifications[0]

    assert notification.business_id == business.id
    assert notification.product_id == product.id
    assert notification.type == "LOW_STOCK"
    assert notification.status == "ACTIVE"
    assert notification.resolved_at is None


def test_stock_movement_updates_low_stock_to_out_of_stock(
    db_session,
    notification_context,
):
    business = notification_context["business"]
    user = notification_context["user"]
    product = notification_context["product"]

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("4.000"),
        Decimal("500.00"),
        user.id,
    )

    first_notification = get_product_notifications(
        db_session,
        product.id,
    )[0]

    stock_out(
        db_session,
        business.id,
        product.id,
        Decimal("4.000"),
        user.id,
    )

    notifications = get_product_notifications(
        db_session,
        product.id,
    )

    assert len(notifications) == 1
    assert notifications[0].id == first_notification.id
    assert notifications[0].type == "OUT_OF_STOCK"
    assert notifications[0].status == "ACTIVE"


def test_stock_recovery_resolves_notification_and_preserves_history(
    db_session,
    notification_context,
):
    business = notification_context["business"]
    user = notification_context["user"]
    product = notification_context["product"]

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("3.000"),
        Decimal("500.00"),
        user.id,
    )

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("10.000"),
        Decimal("500.00"),
        user.id,
    )

    notifications = get_product_notifications(
        db_session,
        product.id,
    )

    assert len(notifications) == 1
    assert notifications[0].status == "RESOLVED"
    assert notifications[0].resolved_at is not None

    stock_out(
        db_session,
        business.id,
        product.id,
        Decimal("9.000"),
        user.id,
    )

    notifications = get_product_notifications(
        db_session,
        product.id,
    )

    assert len(notifications) == 2

    assert notifications[0].status == "RESOLVED"
    assert notifications[1].status == "ACTIVE"
    assert notifications[1].type == "LOW_STOCK"
    assert notifications[0].id != notifications[1].id


def test_reorder_level_update_creates_and_resolves_notification(
    db_session,
    notification_context,
):
    business = notification_context["business"]
    user = notification_context["user"]
    product = notification_context["product"]

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("8.000"),
        Decimal("500.00"),
        user.id,
    )

    assert get_product_notifications(
        db_session,
        product.id,
    ) == []

    update_product(
        db_session,
        business.id,
        product.id,
        {"reorder_level": Decimal("10.000")},
        actor_user_id=user.id,
    )

    notifications = get_product_notifications(
        db_session,
        product.id,
    )

    assert len(notifications) == 1
    assert notifications[0].status == "ACTIVE"
    assert notifications[0].type == "LOW_STOCK"

    update_product(
        db_session,
        business.id,
        product.id,
        {"reorder_level": Decimal("5.000")},
        actor_user_id=user.id,
    )

    notifications = get_product_notifications(
        db_session,
        product.id,
    )

    assert len(notifications) == 1
    assert notifications[0].status == "RESOLVED"
    assert notifications[0].resolved_at is not None


def test_product_deactivation_resolves_active_notification(
    db_session,
    notification_context,
):
    business = notification_context["business"]
    user = notification_context["user"]
    product = notification_context["product"]

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("3.000"),
        Decimal("500.00"),
        user.id,
    )

    deactivate_product(
        db_session,
        business.id,
        product.id,
        actor_user_id=user.id,
    )

    notifications = get_product_notifications(
        db_session,
        product.id,
    )

    assert len(notifications) == 1
    assert notifications[0].status == "RESOLVED"
    assert notifications[0].resolved_at is not None


def test_sync_stock_notification_resolves_existing_alert(
    db_session,
    notification_context,
):
    business = notification_context["business"]
    product = notification_context["product"]

    sync_stock_notification(
        db_session,
        business.id,
        product,
        Decimal("3.000"),
    )

    notification = get_product_notifications(
        db_session,
        product.id,
    )[0]

    assert notification.status == "ACTIVE"

    resolve_active_stock_notification(
        db_session,
        business.id,
        product.id,
    )

    db_session.flush()

    assert notification.status == "RESOLVED"
    assert notification.resolved_at is not None
