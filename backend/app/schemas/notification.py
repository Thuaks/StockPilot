
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotificationResponse(BaseModel):
    """Schema for returning a business notification."""

    id: UUID
    business_id: UUID
    product_id: UUID
    type: str
    title: str
    message: str
    status: str
    created_at: datetime
    resolved_at: datetime | None

    # Read status belongs to the current authenticated member.
    is_read: bool
    read_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class NotificationUnreadCountResponse(BaseModel):
    """Schema for returning the current member's unread count."""

    unread_count: int
