
import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class PurchaseItem(Base):
    __tablename__ = "purchase_items"

    __table_args__ = (
        ForeignKeyConstraint(
            ["business_id", "purchase_id"],
            ["purchases.business_id", "purchases.id"],
            name="fk_purchase_items_business_purchase",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["business_id", "product_id"],
            ["products.business_id", "products.id"],
            name="fk_purchase_items_business_product",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_purchase_items_business_purchase",
            "business_id",
            "purchase_id",
        ),
        Index(
            "ix_purchase_items_business_product",
            "business_id",
            "product_id",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_purchase_items_quantity_positive",
        ),
        CheckConstraint(
            "received_quantity >= 0",
            name="ck_purchase_items_received_quantity_non_negative",
        ),
        CheckConstraint(
            "received_quantity <= quantity",
            name="ck_purchase_items_received_not_above_ordered",
        ),
        CheckConstraint(
            "unit_cost >= 0",
            name="ck_purchase_items_unit_cost_non_negative",
        ),
        CheckConstraint(
            "line_total >= 0",
            name="ck_purchase_items_line_total_non_negative",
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

    purchase_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )

    received_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
        default=Decimal("0.000"),
        server_default="0.000",
    )

    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )

    purchase: Mapped["Purchase"] = relationship(
        "Purchase",
        back_populates="items",
    )
