
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.product import Product
from app.repositories import category as category_repository
from app.repositories import product as product_repository


class ProductSKUConflictError(Exception):
    """Raised when a product SKU already exists in a business."""


class ProductNotFoundError(Exception):
    """Raised when a product does not exist in a business."""


class ProductCategoryNotFoundError(Exception):
    """Raised when a category does not exist in a business."""


def get_products(
    db: Session,
    business_id: UUID,
    include_inactive: bool = False,
) -> list[Product]:
    """Retrieve products belonging to a business."""

    return product_repository.get_products(
        db,
        business_id,
        include_inactive,
    )


def get_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    include_inactive: bool = False,
) -> Product:
    """Retrieve one product belonging to a business."""

    product = product_repository.get_product_by_id(
        db,
        business_id,
        product_id,
        include_inactive,
    )

    if product is None:
        raise ProductNotFoundError(
            "Product not found."
        )

    return product


def validate_category(
    db: Session,
    business_id: UUID,
    category_id: UUID | None,
) -> None:
    """Ensure the category belongs to the current business."""

    if category_id is None:
        return

    category = category_repository.get_category_by_id(
        db,
        business_id,
        category_id,
    )

    if category is None:
        raise ProductCategoryNotFoundError(
            "Category not found in this business."
        )


def create_product(
    db: Session,
    business_id: UUID,
    product_data: dict,
) -> Product:
    """Create a product for a business."""

    validate_category(
        db,
        business_id,
        product_data.get("category_id"),
    )

    existing_product = product_repository.get_product_by_sku(
        db,
        business_id,
        product_data["sku"],
    )

    if existing_product is not None:
        raise ProductSKUConflictError(
            "A product with this SKU already exists."
        )

    try:
        product = product_repository.create_product(
            db,
            business_id,
            product_data,
        )

        db.commit()
        db.refresh(product)

        return product

    except IntegrityError:
        db.rollback()

        raise ProductSKUConflictError(
            "A product with this SKU already exists."
        )


def update_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    update_data: dict,
) -> Product:
    """Update a product belonging to a business."""

    product = get_product(
        db,
        business_id,
        product_id,
    )

    if "category_id" in update_data:
        validate_category(
            db,
            business_id,
            update_data["category_id"],
        )

    new_sku = update_data.get("sku")

    if new_sku is not None:
        existing_product = product_repository.get_product_by_sku(
            db,
            business_id,
            new_sku,
        )

        if (
            existing_product is not None
            and existing_product.id != product.id
        ):
            raise ProductSKUConflictError(
                "A product with this SKU already exists."
            )

    try:
        product = product_repository.update_product(
            db,
            product,
            update_data,
        )

        db.commit()
        db.refresh(product)

        return product

    except IntegrityError:
        db.rollback()

        raise ProductSKUConflictError(
            "A product with this SKU already exists."
        )


def deactivate_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> Product:
    """Deactivate a product without deleting its history."""

    product = get_product(
        db,
        business_id,
        product_id,
    )

    product = product_repository.deactivate_product(
        db,
        product,
    )

    db.commit()
    db.refresh(product)

    return product
