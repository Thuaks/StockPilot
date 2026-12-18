
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Purchase(Base):
    __tablename__ = "purchases"

    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "purchase_number",
            name="uq_purchases_business_purchase_number",
        ),
        UniqueConstraint(
            "business_id",
            "id",
            name="uq_purchases_business_id_id",
        ),
        ForeignKeyConstraint(
            ["business_id", "supplier_id"],
            ["suppliers.business_id", "suppliers.id"],
            name="fk_purchases_business_supplier",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_purchases_business_purchase_date",
            "business_id",
            "purchase_date",
        ),
        Index(
            "ix_purchases_business_supplier",
            "business_id",
            "supplier_id",
        ),
        CheckConstraint(
            "subtotal >= 0",
            name="ck_purchases_subtotal_non_negative",
        ),
        CheckConstraint(
            "tax_amount >= 0",
            name="ck_purchases_tax_amount_non_negative",
        ),
        CheckConstraint(
            "total_amount >= 0",
            name="ck_purchases_total_amount_non_negative",
        ),
        CheckConstraint(
            "status IN ('Draft', 'Partially Received', 'Received', 'Cancelled')",
            name="ck_purchases_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    purchase_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0.00",
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0.00",
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0.00",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Draft",
        server_default="Draft",
    )

    purchase_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    items: Mapped[list["PurchaseItem"]] = relationship(
        "PurchaseItem",
        back_populates="purchase",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
