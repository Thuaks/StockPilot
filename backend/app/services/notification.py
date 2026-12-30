
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import and_, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.pagination import get_offset
from app.models.notification import Notification, NotificationRead
from app.models.product import Product
from app.schemas.notification import NotificationResponse
from app.schemas.pagination import PaginatedResponse


class NotificationNotFoundError(Exception):
    """Raised when a notification does not exist in a business."""


def _get_notification_details(
    product: Product,
    quantity,
) -> tuple[str, str] | None:
    """Determine the appropriate stock notification."""

    if quantity <= 0:
        return (
            "OUT_OF_STOCK",
            f"{product.name} is out of stock.",
        )

    if quantity <= product.reorder_level:
        return (
            "LOW_STOCK",
            (
                f"{product.name} has {quantity} "
                f"remaining. Reorder level: {product.reorder_level}."
            ),
        )

    return None


def sync_stock_notification(
    db: Session,
    business_id: UUID,
    product: Product,
    quantity,
) -> None:
    """Synchronise the active stock notification with current stock."""

    statement = (
        select(Notification)
        .where(
            Notification.business_id == business_id,
            Notification.product_id == product.id,
            Notification.status == "ACTIVE",
        )
        .with_for_update()
    )

    notification = db.scalar(statement)
    details = _get_notification_details(product, quantity)

    if details is None:
        if notification is not None:
            notification.status = "RESOLVED"
            notification.resolved_at = datetime.now(timezone.utc)

        return

    notification_type, message = details
    title = (
        f"Out of stock: {product.name}"
        if notification_type == "OUT_OF_STOCK"
        else f"Low stock: {product.name}"
    )

    if notification is not None:
        notification.type = notification_type
        notification.title = title
        notification.message = message
        notification.resolved_at = None
        return

    notification = Notification(
        business_id=business_id,
        product_id=product.id,
        type=notification_type,
        title=title,
        message=message,
        status="ACTIVE",
    )

    db.add(notification)
    db.flush()


def resolve_active_stock_notification(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> None:
    """Resolve an active stock notification for a product."""

    statement = (
        select(Notification)
        .where(
            Notification.business_id == business_id,
            Notification.product_id == product_id,
            Notification.status == "ACTIVE",
        )
        .with_for_update()
    )

    notification = db.scalar(statement)

    if notification is not None:
        notification.status = "RESOLVED"
        notification.resolved_at = datetime.now(timezone.utc)
        db.flush()


def get_notifications(
    db: Session,
    business_id: UUID,
    user_id: UUID,
    status: str | None = None,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[NotificationResponse]:
    """Retrieve paginated notifications for a business member."""

    filters = [
        Notification.business_id == business_id,
    ]

    if status is not None:
        filters.append(Notification.status == status)

    if unread_only:
        filters.append(NotificationRead.id.is_(None))

    read_join = and_(
        NotificationRead.business_id == business_id,
        NotificationRead.notification_id == Notification.id,
        NotificationRead.user_id == user_id,
    )

    total_statement = (
        select(func.count(Notification.id))
        .select_from(Notification)
        .outerjoin(NotificationRead, read_join)
        .where(*filters)
    )

    total = db.scalar(total_statement) or 0

    statement = (
        select(
            Notification,
            NotificationRead.read_at,
        )
        .outerjoin(NotificationRead, read_join)
        .where(*filters)
        .order_by(
            Notification.created_at.desc(),
            Notification.id.desc(),
        )
        .offset(get_offset(page, page_size))
        .limit(page_size)
    )

    rows = db.execute(statement).all()

    items = [
        NotificationResponse(
            id=notification.id,
            business_id=notification.business_id,
            product_id=notification.product_id,
            type=notification.type,
            title=notification.title,
            message=notification.message,
            status=notification.status,
            created_at=notification.created_at,
            resolved_at=notification.resolved_at,
            is_read=read_at is not None,
            read_at=read_at,
        )
        for notification, read_at in rows
    ]

    return PaginatedResponse[NotificationResponse].create(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_unread_notification_count(
    db: Session,
    business_id: UUID,
    user_id: UUID,
) -> int:
    """Count active unread notifications for a business member."""

    statement = (
        select(func.count(Notification.id))
        .select_from(Notification)
        .outerjoin(
            NotificationRead,
            and_(
                NotificationRead.business_id == business_id,
                NotificationRead.notification_id == Notification.id,
                NotificationRead.user_id == user_id,
            ),
        )
        .where(
            Notification.business_id == business_id,
            Notification.status == "ACTIVE",
            NotificationRead.id.is_(None),
        )
    )

    return db.scalar(statement) or 0


def mark_notification_as_read(
    db: Session,
    business_id: UUID,
    notification_id: UUID,
    user_id: UUID,
) -> None:
    """Mark one business notification as read by a member."""

    notification_statement = (
        select(Notification.id)
        .where(
            Notification.id == notification_id,
            Notification.business_id == business_id,
        )
    )

    if db.scalar(notification_statement) is None:
        raise NotificationNotFoundError("Notification not found.")

    statement = (
        insert(NotificationRead)
        .values(
            business_id=business_id,
            notification_id=notification_id,
            user_id=user_id,
        )
        .on_conflict_do_nothing(
            constraint=(
                "uq_notification_reads_business_notification_user"
            )
        )
    )

    db.execute(statement)
    db.commit()


def mark_all_notifications_as_read(
    db: Session,
    business_id: UUID,
    user_id: UUID,
) -> int:
    """Mark all active unread notifications as read for a member."""

    read_exists = (
        select(NotificationRead.id)
        .where(
            NotificationRead.business_id == business_id,
            NotificationRead.notification_id == Notification.id,
            NotificationRead.user_id == user_id,
        )
        .exists()
    )

    unread_notifications = (
    select(
        Notification.business_id,
        Notification.id,
        literal(user_id),
        func.gen_random_uuid(),
        )
        .where(
            Notification.business_id == business_id,
            Notification.status == "ACTIVE",
            ~read_exists,
        )
    )

    statement = (
        insert(NotificationRead)
        .from_select(
            [
                "business_id",
                "notification_id",
                "user_id",
                "id",
            ],
            unread_notifications,
        )
        .on_conflict_do_nothing(
            constraint=(
                "uq_notification_reads_business_notification_user"
            )
        )
        .returning(NotificationRead.id)
    )

    result = db.execute(statement)
    inserted_count = len(result.fetchall())

    db.commit()

    return inserted_count
