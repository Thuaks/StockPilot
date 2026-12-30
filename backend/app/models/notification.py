
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Notification(Base):
    __tablename__ = "notifications"

    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "id",
            name="uq_notifications_business_id_id",
        ),
        ForeignKeyConstraint(
            ["business_id", "product_id"],
            ["products.business_id", "products.id"],
            name="fk_notifications_business_product",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "type IN ('LOW_STOCK', 'OUT_OF_STOCK')",
            name="ck_notifications_type",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'RESOLVED')",
            name="ck_notifications_status",
        ),
        Index(
            "uq_notifications_active_business_product",
            "business_id",
            "product_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index(
            "ix_notifications_business_status_created_at",
            "business_id",
            "status",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class NotificationRead(Base):
    __tablename__ = "notification_reads"

    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "notification_id",
            "user_id",
            name="uq_notification_reads_business_notification_user",
        ),
        ForeignKeyConstraint(
            ["business_id", "notification_id"],
            ["notifications.business_id", "notifications.id"],
            name="fk_notification_reads_business_notification",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["business_id", "user_id"],
            [
                "business_memberships.business_id",
                "business_memberships.user_id",
            ],
            name="fk_notification_reads_business_membership",
            ondelete="CASCADE",
        ),
        Index(
            "ix_notification_reads_business_user",
            "business_id",
            "user_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
