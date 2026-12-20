
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.pagination import get_offset
from app.models.payment import Payment
from app.models.sale import Sale
from app.models.sale_item import SaleItem


def get_sales(
    db: Session,
    business_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Sale], int]:
    """Retrieve a paginated list of sales belonging to a business."""

    filters = Sale.business_id == business_id

    total = db.scalar(
        select(func.count(Sale.id)).where(filters)
    ) or 0

    statement = (
        select(Sale)
        .options(
            selectinload(Sale.items),
            selectinload(Sale.payments),
        )
        .where(filters)
        .order_by(
            Sale.sale_date.desc(),
            Sale.id.desc(),
        )
        .offset(get_offset(page, page_size))
        .limit(page_size)
    )

    sales = list(db.scalars(statement).all())

    return sales, total


def get_sale_by_id(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
) -> Sale | None:
    """Retrieve a sale with its items and payments."""

    statement = (
        select(Sale)
        .options(
            selectinload(Sale.items),
            selectinload(Sale.payments),
        )
        .where(
            Sale.id == sale_id,
            Sale.business_id == business_id,
        )
    )

    return db.scalar(statement)


def get_sale_by_id_for_update(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
) -> Sale | None:
    """Retrieve and lock a sale for safe modification."""

    statement = (
        select(Sale)
        .where(
            Sale.id == sale_id,
            Sale.business_id == business_id,
        )
        .with_for_update()
    )

    sale = db.scalar(statement)

    if sale is None:
        return None

    item_statement = (
        select(SaleItem)
        .where(
            SaleItem.business_id == business_id,
            SaleItem.sale_id == sale_id,
        )
        .order_by(SaleItem.id.asc())
        .with_for_update()
    )

    payment_statement = (
        select(Payment)
        .where(
            Payment.business_id == business_id,
            Payment.sale_id == sale_id,
        )
        .order_by(Payment.id.asc())
        .with_for_update()
    )

    items = list(db.scalars(item_statement).all())
    payments = list(db.scalars(payment_statement).all())

    sale.items = items
    sale.payments = payments

    return sale


def get_sale_by_number(
    db: Session,
    business_id: UUID,
    sale_number: str,
) -> Sale | None:
    """Retrieve a sale by its number within a business."""

    statement = select(Sale).where(
        Sale.business_id == business_id,
        Sale.sale_number == sale_number,
    )

    return db.scalar(statement)


def create_sale(
    db: Session,
    business_id: UUID,
    sale_number: str,
    created_by: UUID,
    customer_id: UUID | None,
    sale_source: str,
    discount_amount: Decimal,
    tax_amount: Decimal,
) -> Sale:
    """Create a sale record."""

    sale = Sale(
        business_id=business_id,
        sale_number=sale_number,
        created_by=created_by,
        customer_id=customer_id,
        sale_source=sale_source,
        discount_amount=discount_amount,
        tax_amount=tax_amount,
    )

    db.add(sale)
    db.flush()

    return sale


def create_sale_item(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
    product_id: UUID,
    product_name: str,
    product_description: str | None,
    sku: str,
    quantity: Decimal,
    unit_price: Decimal,
    unit_cost: Decimal,
    discount_amount: Decimal,
    tax_amount: Decimal,
    line_total: Decimal,
) -> SaleItem:
    """Create an item belonging to a sale."""

    item = SaleItem(
        business_id=business_id,
        sale_id=sale_id,
        product_id=product_id,
        product_name=product_name,
        product_description=product_description,
        sku=sku,
        quantity=quantity,
        unit_price=unit_price,
        unit_cost=unit_cost,
        discount_amount=discount_amount,
        tax_amount=tax_amount,
        line_total=line_total,
    )

    db.add(item)
    db.flush()

    return item


def update_sale(
    db: Session,
    sale: Sale,
    update_data: dict,
) -> Sale:
    """Update sale fields."""

    for field, value in update_data.items():
        setattr(sale, field, value)

    db.flush()

    return sale


def delete_sale_items(
    db: Session,
    items: list[SaleItem],
) -> None:
    """Delete sale items before replacing them."""

    for item in items:
        db.delete(item)

    db.flush()


def delete_sale(
    db: Session,
    sale: Sale,
) -> None:
    """Delete a sale."""

    db.delete(sale)
    db.flush()


def create_payment(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
    amount: Decimal,
    payment_method: str,
    transaction_reference: str | None,
    status: str = "Completed",
) -> Payment:
    """Create a payment record for a sale."""

    payment = Payment(
        business_id=business_id,
        sale_id=sale_id,
        amount=amount,
        payment_method=payment_method,
        transaction_reference=transaction_reference,
        status=status,
    )

    db.add(payment)
    db.flush()

    return payment
