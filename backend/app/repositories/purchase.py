from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.pagination import get_offset
from app.models.purchase import Purchase
from app.models.purchase_item import PurchaseItem


def get_purchases(
    db: Session,
    business_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Purchase], int]:
    """Retrieve a paginated list of purchases belonging to a business."""

    filters = Purchase.business_id == business_id

    total = db.scalar(
        select(func.count(Purchase.id)).where(filters)
    ) or 0

    statement = (
        select(Purchase)
        .options(selectinload(Purchase.items))
        .where(filters)
        .order_by(
            Purchase.purchase_date.desc(),
            Purchase.id.desc(),
        )
        .offset(get_offset(page, page_size))
        .limit(page_size)
    )

    purchases = list(db.scalars(statement).all())

    return purchases, total


def get_purchase_by_id(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
) -> Purchase | None:
    """Retrieve a purchase and its items within a business."""

    statement = (
        select(Purchase)
        .options(selectinload(Purchase.items))
        .where(
            Purchase.id == purchase_id,
            Purchase.business_id == business_id,
        )
    )

    return db.scalar(statement)


def get_purchase_by_id_for_update(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
) -> Purchase | None:
    """Retrieve and lock a purchase and its items for safe modification."""

    statement = (
        select(Purchase)
        .where(
            Purchase.id == purchase_id,
            Purchase.business_id == business_id,
        )
        .with_for_update()
    )

    purchase = db.scalar(statement)

    if purchase is None:
        return None

    item_statement = (
        select(PurchaseItem)
        .where(
            PurchaseItem.business_id == business_id,
            PurchaseItem.purchase_id == purchase_id,
        )
        .order_by(PurchaseItem.id.asc())
        .with_for_update()
    )

    items = list(db.scalars(item_statement).all())

    purchase.items = items

    return purchase


def get_purchase_by_number(
    db: Session,
    business_id: UUID,
    purchase_number: str,
) -> Purchase | None:
    """Retrieve a purchase by its number within a business."""

    statement = select(Purchase).where(
        Purchase.business_id == business_id,
        Purchase.purchase_number == purchase_number,
    )

    return db.scalar(statement)


def get_purchase_item_by_id(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
    purchase_item_id: UUID,
) -> PurchaseItem | None:
    """Retrieve a purchase item within its business and purchase."""

    statement = select(PurchaseItem).where(
        PurchaseItem.id == purchase_item_id,
        PurchaseItem.business_id == business_id,
        PurchaseItem.purchase_id == purchase_id,
    )

    return db.scalar(statement)


def get_purchase_items(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
) -> list[PurchaseItem]:
    """Retrieve all items belonging to a purchase."""

    statement = (
        select(PurchaseItem)
        .where(
            PurchaseItem.business_id == business_id,
            PurchaseItem.purchase_id == purchase_id,
        )
        .order_by(PurchaseItem.id.asc())
    )

    return list(db.scalars(statement).all())


def create_purchase(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
    purchase_number: str,
    created_by: UUID,
    tax_amount: Decimal,
) -> Purchase:
    """Create a purchase record."""

    purchase = Purchase(
        business_id=business_id,
        supplier_id=supplier_id,
        purchase_number=purchase_number,
        created_by=created_by,
        tax_amount=tax_amount,
    )

    db.add(purchase)
    db.flush()

    return purchase


def create_purchase_item(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
    product_id: UUID,
    quantity: Decimal,
    unit_cost: Decimal,
    line_total: Decimal,
) -> PurchaseItem:
    """Create an item belonging to a purchase."""

    item = PurchaseItem(
        business_id=business_id,
        purchase_id=purchase_id,
        product_id=product_id,
        quantity=quantity,
        unit_cost=unit_cost,
        line_total=line_total,
    )

    db.add(item)
    db.flush()

    return item


def update_purchase(
    db: Session,
    purchase: Purchase,
    update_data: dict,
) -> Purchase:
    """Update purchase fields."""

    for field, value in update_data.items():
        setattr(purchase, field, value)

    db.flush()

    return purchase


def update_purchase_item(
    db: Session,
    item: PurchaseItem,
    update_data: dict,
) -> PurchaseItem:
    """Update an existing purchase item."""

    for field, value in update_data.items():
        setattr(item, field, value)

    db.flush()

    return item


def delete_purchase_items(
    db: Session,
    items: list[PurchaseItem],
) -> None:
    """Delete purchase items before replacing them."""

    for item in items:
        db.delete(item)

    db.flush()


def delete_purchase(
    db: Session,
    purchase: Purchase,
) -> None:
    """Delete a purchase."""

    db.delete(purchase)
    db.flush()
