
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.pagination import DEFAULT_PAGE_SIZE
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.repositories import inventory as inventory_repository
from app.repositories import stock_movement as movement_repository
from app.schemas.inventory import StockMovementResponse
from app.schemas.pagination import PaginatedResponse
from app.services.audit import create_audit_log
from app.services.notification import sync_stock_notification


CENT = Decimal("0.01")
ZERO = Decimal("0.00")


class InventoryProductNotFoundError(Exception):
    """Raised when a product does not exist or is inactive."""


class InsufficientStockError(Exception):
    """Raised when an operation would result in negative stock."""


class InvalidStockMovementError(Exception):
    """Raised when a stock movement contains invalid values."""


def get_inventory(
    db: Session,
    business_id: UUID,
) -> list[Inventory]:
    """Retrieve inventory balances for a business."""

    return inventory_repository.get_inventory(
        db,
        business_id,
    )


def get_product_inventory(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> Inventory | None:
    """Retrieve the inventory balance for one product."""

    return inventory_repository.get_inventory_by_product(
        db,
        business_id,
        product_id,
    )


def get_stock_movements(
    db: Session,
    business_id: UUID,
    product_id: UUID | None = None,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> PaginatedResponse[StockMovementResponse]:
    """Retrieve paginated stock movement history."""

    movements, total = movement_repository.get_stock_movements(
        db,
        business_id,
        product_id,
        page,
        page_size,
    )

    return PaginatedResponse[StockMovementResponse].create(
        items=movements,
        total=total,
        page=page,
        page_size=page_size,
    )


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
        raise InventoryProductNotFoundError(
            "Active product not found in this business."
        )

    return product


def _get_or_create_locked_inventory(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> Inventory:
    """Retrieve or create an inventory record while holding the product lock."""

    inventory = inventory_repository.get_inventory_by_product_for_update(
        db,
        business_id,
        product_id,
    )

    if inventory is None:
        inventory = inventory_repository.create_inventory(
            db,
            business_id,
            product_id,
        )

    return inventory


def _perform_stock_movement(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    movement_type: str,
    quantity: Decimal,
    unit_cost: Decimal | None,
    created_by: UUID,
    notes: str | None = None,
    ip_address: str | None = None,
) -> tuple[Inventory, StockMovement]:
    """Apply a stock movement and audit it within one transaction."""

    if quantity <= ZERO:
        raise InvalidStockMovementError(
            "Movement quantity must be greater than zero."
        )

    if unit_cost is not None and unit_cost < ZERO:
        raise InvalidStockMovementError(
            "Unit cost cannot be negative."
        )

    product = _get_locked_product(
        db,
        business_id,
        product_id,
    )

    inventory = _get_or_create_locked_inventory(
        db,
        business_id,
        product.id,
    )

    previous_quantity = inventory.quantity_on_hand
    previous_average_cost = inventory.average_cost

    incoming_types = ("IN", "ADJUSTMENT_IN")
    outgoing_types = ("OUT", "ADJUSTMENT_OUT")

    if movement_type in incoming_types:
        new_quantity = previous_quantity + quantity

        if unit_cost is None:
            unit_cost = (
                previous_average_cost
                if previous_quantity > ZERO
                else product.cost_price
            )

        current_stock_value = (
            previous_quantity * previous_average_cost
        )
        incoming_stock_value = quantity * unit_cost

        new_average_cost = (
            (current_stock_value + incoming_stock_value)
            / new_quantity
        ).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )

    elif movement_type in outgoing_types:
        if quantity > previous_quantity:
            raise InsufficientStockError(
                f"Insufficient stock. Available quantity: {previous_quantity}."
            )

        new_quantity = previous_quantity - quantity
        new_average_cost = previous_average_cost
        unit_cost = previous_average_cost

    else:
        raise InvalidStockMovementError(
            "Unsupported stock movement type."
        )

    inventory.quantity_on_hand = new_quantity
    inventory.average_cost = new_average_cost

    db.flush()

    sync_stock_notification(
        db=db,
        business_id=business_id,
        product=product,
        quantity=new_quantity,
    )

    movement = movement_repository.create_stock_movement(
        db=db,
        business_id=business_id,
        product_id=product.id,
        movement_type=movement_type,
        quantity=quantity,
        unit_cost=unit_cost,
        created_by=created_by,
        notes=notes,
    )

    if movement_type == "IN":
        audit_action = "STOCK_RECEIVED"
    elif movement_type == "OUT":
        audit_action = "STOCK_REMOVED"
    else:
        audit_action = "STOCK_ADJUSTED"

    create_audit_log(
        db=db,
        user_id=created_by,
        business_id=business_id,
        action=audit_action,
        entity_type="Inventory",
        entity_id=inventory.id,
        ip_address=ip_address,
        details={
            "product_id": str(product.id),
            "stock_movement_id": str(movement.id),
            "movement_type": movement_type,
            "quantity": str(quantity),
            "quantity_before": str(previous_quantity),
            "quantity_after": str(new_quantity),
            "average_cost_before": str(previous_average_cost),
            "average_cost_after": str(new_average_cost),
            "unit_cost": str(unit_cost),
            "notes": notes,
        },
    )

    return inventory, movement


def _execute_stock_operation(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    movement_type: str,
    quantity: Decimal,
    unit_cost: Decimal | None,
    created_by: UUID,
    notes: str | None = None,
    ip_address: str | None = None,
) -> tuple[Inventory, StockMovement]:
    """Execute a stock operation atomically."""

    try:
        inventory, movement = _perform_stock_movement(
            db=db,
            business_id=business_id,
            product_id=product_id,
            movement_type=movement_type,
            quantity=quantity,
            unit_cost=unit_cost,
            created_by=created_by,
            notes=notes,
            ip_address=ip_address,
        )

        db.commit()

        db.refresh(inventory)
        db.refresh(movement)

        return inventory, movement

    except Exception:
        db.rollback()
        raise


def stock_in(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    quantity: Decimal,
    unit_cost: Decimal,
    created_by: UUID,
    notes: str | None = None,
    *,
    ip_address: str | None = None,
) -> tuple[Inventory, StockMovement]:
    """Receive stock into inventory."""

    return _execute_stock_operation(
        db=db,
        business_id=business_id,
        product_id=product_id,
        movement_type="IN",
        quantity=quantity,
        unit_cost=unit_cost,
        created_by=created_by,
        notes=notes,
        ip_address=ip_address,
    )


def stock_out(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    quantity: Decimal,
    created_by: UUID,
    notes: str | None = None,
    *,
    ip_address: str | None = None,
) -> tuple[Inventory, StockMovement]:
    """Remove stock from inventory."""

    return _execute_stock_operation(
        db=db,
        business_id=business_id,
        product_id=product_id,
        movement_type="OUT",
        quantity=quantity,
        unit_cost=ZERO,
        created_by=created_by,
        notes=notes,
        ip_address=ip_address,
    )


def adjust_stock(
    db: Session,
    business_id: UUID,
    product_id: UUID,
    adjustment_type: str,
    quantity: Decimal,
    unit_cost: Decimal | None,
    created_by: UUID,
    notes: str,
    *,
    ip_address: str | None = None,
) -> tuple[Inventory, StockMovement]:
    """Correct inventory quantities through a recorded adjustment."""

    normalized_type = adjustment_type.strip().upper()

    if normalized_type == "INCREASE":
        movement_type = "ADJUSTMENT_IN"
    elif normalized_type == "DECREASE":
        movement_type = "ADJUSTMENT_OUT"
    else:
        raise InvalidStockMovementError(
            "Adjustment type must be INCREASE or DECREASE."
        )

    return _execute_stock_operation(
        db=db,
        business_id=business_id,
        product_id=product_id,
        movement_type=movement_type,
        quantity=quantity,
        unit_cost=unit_cost,
        created_by=created_by,
        notes=notes,
        ip_address=ip_address,
    )
