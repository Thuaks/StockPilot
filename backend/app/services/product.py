
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.product import Product
from app.repositories import category as category_repository
from app.repositories import product as product_repository
from app.services.audit import create_audit_log
from app.services.notification import (
    resolve_active_stock_notification,
    sync_stock_notification,
)


PRODUCT_SKU_CONSTRAINT = "uq_products_business_sku"


def _is_product_sku_unique_violation(
    exc: IntegrityError,
) -> bool:
    """Check whether an integrity error is caused by a duplicate SKU."""

    diagnostics = getattr(exc.orig, "diag", None)
    constraint_name = getattr(
        diagnostics,
        "constraint_name",
        None,
    )

    return constraint_name == PRODUCT_SKU_CONSTRAINT


class ProductSKUConflictError(Exception):
    """Raised when a product SKU already exists in a business."""


class ProductNotFoundError(Exception):
    """Raised when a product does not exist in a business."""


class ProductCategoryNotFoundError(Exception):
    """Raised when a category does not exist in a business."""


AUDITABLE_PRODUCT_FIELDS = {
    "name",
    "sku",
    "description",
    "unit_of_measure",
    "cost_price",
    "selling_price",
    "reorder_level",
    "category_id",
    "is_active",
}


def _audit_value(value):
    """Convert product values into JSON-compatible values."""

    if isinstance(value, (Decimal, UUID)):
        return str(value)

    return value


def _get_locked_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> Product:
    """Retrieve and lock an active product within a business."""

    statement = (
        select(Product)
        .where(
            Product.id == product_id,
            Product.business_id == business_id,
            Product.is_active.is_(True),
        )
        .with_for_update()
    )

    product = db.scalar(statement)

    if product is None:
        raise ProductNotFoundError("Product not found.")

    return product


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
        raise ProductNotFoundError("Product not found.")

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
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Product:
    """Create a product and record the action in the same transaction."""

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

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="PRODUCT_CREATED",
            entity_type="Product",
            entity_id=product.id,
            details={
                "name": product.name,
                "sku": product.sku,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(product)

        return product

    except IntegrityError as exc:
        db.rollback()

        if _is_product_sku_unique_violation(exc):
            raise ProductSKUConflictError(
                "A product with this SKU already exists."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def update_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    update_data: dict,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Product:
    """Update a product and record its changes."""

    product = _get_locked_product(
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

    changes = {}

    for field in update_data:
        if field not in AUDITABLE_PRODUCT_FIELDS:
            continue

        changes[field] = {
            "old": _audit_value(getattr(product, field)),
            "new": _audit_value(update_data[field]),
        }

    try:
        product = product_repository.update_product(
            db,
            product,
            update_data,
        )

        if "reorder_level" in update_data:
            inventory_statement = select(Inventory).where(
                Inventory.business_id == business_id,
                Inventory.product_id == product.id,
            )

            inventory = db.scalar(inventory_statement)

            quantity = (
                inventory.quantity_on_hand
                if inventory is not None
                else Decimal("0.000")
            )

            sync_stock_notification(
                db=db,
                business_id=business_id,
                product=product,
                quantity=quantity,
            )

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="PRODUCT_UPDATED",
            entity_type="Product",
            entity_id=product.id,
            details={
                "name": product.name,
                "sku": product.sku,
                "changes": changes,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(product)

        return product

    except IntegrityError as exc:
        db.rollback()

        if _is_product_sku_unique_violation(exc):
            raise ProductSKUConflictError(
                "A product with this SKU already exists."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def deactivate_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Product:
    """Deactivate a product and record the action."""

    product = _get_locked_product(
        db,
        business_id,
        product_id,
    )

    try:
        product = product_repository.deactivate_product(
            db,
            product,
        )

        resolve_active_stock_notification(
            db=db,
            business_id=business_id,
            product_id=product.id,
        )

        create_audit_log(
            db=db,
            user_id=actor_user_id,
            business_id=business_id,
            action="PRODUCT_DEACTIVATED",
            entity_type="Product",
            entity_id=product.id,
            details={
                "name": product.name,
                "sku": product.sku,
                "is_active": {
                    "old": True,
                    "new": False,
                },
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(product)

        return product

    except Exception:
        db.rollback()
        raise
