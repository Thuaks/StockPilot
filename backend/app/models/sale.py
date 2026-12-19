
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


class Sale(Base):
    __tablename__ = "sales"

    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "sale_number",
            name="uq_sales_business_sale_number",
        ),
        ForeignKeyConstraint(
            ["business_id", "customer_id"],
            ["customers.business_id", "customers.id"],
            name="fk_sales_business_customer",
            ondelete="SET NULL (customer_id)",
        ),
        UniqueConstraint(
            "business_id",
            "id",
            name="uq_sales_business_id_id",
        ),
        Index(
            "ix_sales_business_sale_date",
            "business_id",
            "sale_date",
        ),
        Index(
            "ix_sales_business_customer",
            "business_id",
            "customer_id",
        ),
        CheckConstraint(
            "subtotal >= 0",
            name="ck_sales_subtotal_non_negative",
        ),
        CheckConstraint(
            "discount_amount >= 0",
            name="ck_sales_discount_non_negative",
        ),
        CheckConstraint(
            "tax_amount >= 0",
            name="ck_sales_tax_non_negative",
        ),
        CheckConstraint(
            "total_amount >= 0",
            name="ck_sales_total_non_negative",
        ),
        CheckConstraint(
            "status IN ('Draft', 'Completed', 'Cancelled', 'Refunded')",
            name="ck_sales_valid_status",
        ),
        CheckConstraint(
            "payment_status IN ('Unpaid', 'Partially Paid', 'Paid')",
            name="ck_sales_valid_payment_status",
        ),
        CheckConstraint(
            "sale_source IN ('POS', 'MANUAL')",
            name="ck_sales_valid_source",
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

    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    sale_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=0,
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=0,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=0,
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=0,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Draft",
        server_default="Draft",
    )

    payment_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Unpaid",
        server_default="Unpaid",
    )

    sale_source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="MANUAL",
        server_default="MANUAL",
    )

    sale_date: Mapped[datetime] = mapped_column(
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

    items: Mapped[list["SaleItem"]] = relationship(
        "SaleItem",
        back_populates="sale",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    payments: Mapped[list["Payment"]] = relationship(
        "Payment",
        back_populates="sale",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
