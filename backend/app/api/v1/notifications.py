from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_membership
from app.core.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.db.session import get_db
from app.models.business_membership import BusinessMembership
from app.schemas.notification import (
    NotificationResponse,
    NotificationUnreadCountResponse,
)
from app.schemas.pagination import PaginatedResponse
from app.services.notification import (
    NotificationNotFoundError,
    get_notifications,
    get_unread_notification_count,
    mark_all_notifications_as_read,
    mark_notification_as_read,
)


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
)


@router.get(
    "",
    response_model=PaginatedResponse[NotificationResponse],
)
def list_notifications(
    notification_status: str | None = Query(
        default=None,
        alias="status",
    ),
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(
        default=DEFAULT_PAGE_SIZE,
        ge=1,
        le=MAX_PAGE_SIZE,
    ),
    membership: BusinessMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    """List paginated notifications for the selected business."""

    if (
        notification_status is not None
        and notification_status not in {"ACTIVE", "RESOLVED"}
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Status must be ACTIVE or RESOLVED.",
        )

    return get_notifications(
        db=db,
        business_id=membership.business_id,
        user_id=membership.user_id,
        status=notification_status,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/unread-count",
    response_model=NotificationUnreadCountResponse,
)
def retrieve_unread_notification_count(
    membership: BusinessMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    """Retrieve the current member's active unread notification count."""

    unread_count = get_unread_notification_count(
        db=db,
        business_id=membership.business_id,
        user_id=membership.user_id,
    )

    return NotificationUnreadCountResponse(
        unread_count=unread_count,
    )


@router.patch("/read-all")
def mark_all_notifications_read(
    membership: BusinessMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    """Mark all active unread notifications as read for the current member."""

    updated_count = mark_all_notifications_as_read(
        db=db,
        business_id=membership.business_id,
        user_id=membership.user_id,
    )

    return {
        "updated_count": updated_count,
    }


@router.patch("/{notification_id}/read")
def mark_one_notification_read(
    notification_id: UUID,
    membership: BusinessMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    """Mark one business notification as read by the current member."""

    try:
        mark_notification_as_read(
            db=db,
            business_id=membership.business_id,
            notification_id=notification_id,
            user_id=membership.user_id,
        )

    except NotificationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "message": "Notification marked as read.",
    }
