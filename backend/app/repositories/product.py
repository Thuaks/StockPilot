
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product


def get_products(
    db: Session,
    business_id: UUID,
    include_inactive: bool = False,
) -> list[Product]:
    """Retrieve products belonging to a business."""

    statement = select(Product).where(
        Product.business_id == business_id,
    )

    if not include_inactive:
        statement = statement.where(
            Product.is_active.is_(True),
        )

    statement = statement.order_by(Product.name.asc())

    return list(db.scalars(statement).all())


def get_product_by_id(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    include_inactive: bool = False,
) -> Product | None:
    """Retrieve a product within a specific business."""

    statement = select(Product).where(
        Product.id == product_id,
        Product.business_id == business_id,
    )

    if not include_inactive:
        statement = statement.where(
            Product.is_active.is_(True),
        )

    return db.scalar(statement)


def get_product_by_sku(
    db: Session,
    business_id: UUID,
    sku: str,
) -> Product | None:
    """Find a product by SKU within a specific business."""

    statement = select(Product).where(
        Product.business_id == business_id,
        Product.sku == sku,
    )

    return db.scalar(statement)


def create_product(
    db: Session,
    business_id: UUID,
    product_data: dict,
) -> Product:
    """Create a product for a specific business."""

    product = Product(
        business_id=business_id,
        **product_data,
    )

    db.add(product)
    db.flush()

    return product


def update_product(
    db: Session,
    product: Product,
    update_data: dict,
) -> Product:
    """Update the supplied product fields."""

    for field, value in update_data.items():
        setattr(product, field, value)

    db.flush()

    return product


def deactivate_product(
    db: Session,
    product: Product,
) -> Product:
    """Deactivate a product without deleting its history."""

    product.is_active = False

    db.flush()

    return product