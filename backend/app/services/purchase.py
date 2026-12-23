
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.purchase import Purchase
from app.repositories import product as product_repository
from app.repositories import purchase as purchase_repository
from app.repositories import supplier as supplier_repository
from app.schemas.pagination import PaginatedResponse
from app.schemas.purchase import PurchaseResponse
from app.services.audit import create_audit_log
from app.services.inventory import (
    InventoryProductNotFoundError,
    _perform_stock_movement,
)


CENT = Decimal("0.01")
PURCHASE_NUMBER_CONSTRAINT = "uq_purchases_business_purchase_number"


def _is_purchase_number_unique_violation(exc: IntegrityError) -> bool:
    """Check whether an integrity error is caused by a duplicate purchase number."""

    diagnostics = getattr(exc.orig, "diag", None)

    constraint_name = getattr(
        diagnostics,
        "constraint_name",
        None,
    )

    return constraint_name == PURCHASE_NUMBER_CONSTRAINT


class PurchaseNotFoundError(Exception):
    """Raised when a purchase does not exist in a business."""


class PurchaseSupplierNotFoundError(Exception):
    """Raised when a supplier does not exist in the business."""


class PurchaseProductNotFoundError(Exception):
    """Raised when a product does not exist or is inactive."""


class PurchaseNumberConflictError(Exception):
    """Raised when a purchase number already exists in a business."""


class PurchaseNotEditableError(Exception):
    """Raised when a purchase cannot be edited."""


class PurchaseNotDeletableError(Exception):
    """Raised when a purchase cannot be deleted."""


class PurchaseCancelledError(Exception):
    """Raised when attempting to receive a cancelled purchase."""


class PurchaseAlreadyCompletedError(Exception):
    """Raised when attempting to receive a completed purchase."""


class PurchaseItemNotFoundError(Exception):
    """Raised when a purchase item does not belong to the purchase."""


class PurchaseQuantityExceededError(Exception):
    """Raised when received quantity exceeds the outstanding quantity."""


def _calculate_line_total(
    quantity: Decimal,
    unit_cost: Decimal,
) -> Decimal:
    """Calculate a purchase item's total cost."""

    return (quantity * unit_cost).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


def _calculate_subtotal(items: list[dict]) -> Decimal:
    """Calculate the subtotal for purchase items."""

    return sum(
        (
            _calculate_line_total(
                item["quantity"],
                item["unit_cost"],
            )
            for item in items
        ),
        Decimal("0.00"),
    ).quantize(CENT, rounding=ROUND_HALF_UP)


def _validate_supplier(
    db: Session,
    business_id: UUID,
    supplier_id: UUID,
) -> None:
    """Confirm that a supplier belongs to the business."""

    supplier = supplier_repository.get_supplier_by_id(
        db,
        business_id,
        supplier_id,
    )

    if supplier is None:
        raise PurchaseSupplierNotFoundError(
            "Supplier not found."
        )


def _validate_product(
    db: Session,
    business_id: UUID,
    product_id: UUID,
) -> None:
    """Confirm that a product belongs to the business and is active."""

    product = product_repository.get_product_by_id(
        db,
        business_id,
        product_id,
    )

    if product is None:
        raise PurchaseProductNotFoundError(
            "Product not found or is inactive."
        )


def _purchase_audit_snapshot(purchase: Purchase) -> dict:
    """Build a JSON-safe snapshot of a purchase and its items."""

    return {
        "purchase_number": purchase.purchase_number,
        "supplier_id": str(purchase.supplier_id),
        "status": purchase.status,
        "subtotal": str(purchase.subtotal),
        "tax_amount": str(purchase.tax_amount),
        "total_amount": str(purchase.total_amount),
        "items": [
            {
                "product_id": str(item.product_id),
                "quantity": str(item.quantity),
                "received_quantity": str(item.received_quantity),
                "unit_cost": str(item.unit_cost),
                "line_total": str(item.line_total),
            }
            for item in purchase.items
        ],
    }


def get_purchases(
    db: Session,
    business_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[PurchaseResponse]:
    """Retrieve a paginated list of purchases belonging to a business."""

    purchases, total = purchase_repository.get_purchases(
        db,
        business_id,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[PurchaseResponse].create(
        items=purchases,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_purchase(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
) -> Purchase:
    """Retrieve one purchase belonging to a business."""

    purchase = purchase_repository.get_purchase_by_id(
        db,
        business_id,
        purchase_id,
    )

    if purchase is None:
        raise PurchaseNotFoundError(
            "Purchase not found."
        )

    return purchase


def create_purchase(
    db: Session,
    business_id: UUID,
    created_by: UUID,
    purchase_data: dict,
    *,
    ip_address: str | None = None,
) -> Purchase:
    """Create a purchase, its items and its audit record atomically."""

    try:
        supplier_id = purchase_data["supplier_id"]
        purchase_number = purchase_data["purchase_number"]
        tax_amount = purchase_data.get(
            "tax_amount",
            Decimal("0.00"),
        )
        items = purchase_data["items"]

        _validate_supplier(
            db,
            business_id,
            supplier_id,
        )

        existing_purchase = purchase_repository.get_purchase_by_number(
            db,
            business_id,
            purchase_number,
        )

        if existing_purchase is not None:
            raise PurchaseNumberConflictError(
                "A purchase with this number already exists."
            )

        for item in items:
            _validate_product(
                db,
                business_id,
                item["product_id"],
            )

        subtotal = _calculate_subtotal(items)
        total_amount = (subtotal + tax_amount).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )

        purchase = purchase_repository.create_purchase(
            db=db,
            business_id=business_id,
            supplier_id=supplier_id,
            purchase_number=purchase_number,
            created_by=created_by,
            tax_amount=tax_amount,
        )

        for item in items:
            line_total = _calculate_line_total(
                item["quantity"],
                item["unit_cost"],
            )

            purchase_repository.create_purchase_item(
                db=db,
                business_id=business_id,
                purchase_id=purchase.id,
                product_id=item["product_id"],
                quantity=item["quantity"],
                unit_cost=item["unit_cost"],
                line_total=line_total,
            )

        purchase_repository.update_purchase(
            db,
            purchase,
            {
                "subtotal": subtotal,
                "total_amount": total_amount,
            },
        )

        db.flush()

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=created_by,
            action="PURCHASE_CREATED",
            entity_type="Purchase",
            entity_id=purchase.id,
            details={
                "purchase_number": purchase.purchase_number,
                "supplier_id": str(supplier_id),
                "subtotal": str(subtotal),
                "tax_amount": str(tax_amount),
                "total_amount": str(total_amount),
                "items": [
                    {
                        "product_id": str(item["product_id"]),
                        "quantity": str(item["quantity"]),
                        "unit_cost": str(item["unit_cost"]),
                        "line_total": str(
                            _calculate_line_total(
                                item["quantity"],
                                item["unit_cost"],
                            )
                        ),
                    }
                    for item in items
                ],
            },
            ip_address=ip_address,
        )

        db.commit()

        return get_purchase(
            db,
            business_id,
            purchase.id,
        )

    except IntegrityError as exc:
        db.rollback()

        if _is_purchase_number_unique_violation(exc):
            raise PurchaseNumberConflictError(
                "A purchase with this number already exists."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def update_purchase(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
    update_data: dict,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Purchase:
    """Update a draft purchase and record the changes atomically."""

    try:
        purchase = purchase_repository.get_purchase_by_id_for_update(
            db,
            business_id,
            purchase_id,
        )

        if purchase is None:
            raise PurchaseNotFoundError(
                "Purchase not found."
            )

        if purchase.status != "Draft":
            raise PurchaseNotEditableError(
                "Only draft purchases can be edited."
            )

        previous_snapshot = _purchase_audit_snapshot(purchase)

        if "supplier_id" in update_data:
            _validate_supplier(
                db,
                business_id,
                update_data["supplier_id"],
            )

        if "items" in update_data:
            items = update_data["items"]

            for item in items:
                _validate_product(
                    db,
                    business_id,
                    item["product_id"],
                )

            purchase_repository.delete_purchase_items(
                db,
                purchase.items,
            )

            subtotal = _calculate_subtotal(items)

            for item in items:
                line_total = _calculate_line_total(
                    item["quantity"],
                    item["unit_cost"],
                )

                purchase_repository.create_purchase_item(
                    db=db,
                    business_id=business_id,
                    purchase_id=purchase.id,
                    product_id=item["product_id"],
                    quantity=item["quantity"],
                    unit_cost=item["unit_cost"],
                    line_total=line_total,
                )

            purchase_repository.update_purchase(
                db,
                purchase,
                {"subtotal": subtotal},
            )

        tax_amount = update_data.get(
            "tax_amount",
            purchase.tax_amount,
        )

        subtotal = (
            _calculate_subtotal(update_data["items"])
            if "items" in update_data
            else purchase.subtotal
        )

        total_amount = (subtotal + tax_amount).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )

        fields_to_update = {
            "tax_amount": tax_amount,
            "total_amount": total_amount,
        }

        if "supplier_id" in update_data:
            fields_to_update["supplier_id"] = update_data[
                "supplier_id"
            ]

        purchase_repository.update_purchase(
            db,
            purchase,
            fields_to_update,
        )

        db.flush()

        # Reload the items relationship so the audit snapshot
        # contains the replacement items rather than stale objects.
        db.expire(purchase, ["items"])

        updated_snapshot = _purchase_audit_snapshot(purchase)

        if previous_snapshot != updated_snapshot:
            create_audit_log(
                db=db,
                business_id=business_id,
                user_id=actor_user_id,
                action="PURCHASE_UPDATED",
                entity_type="Purchase",
                entity_id=purchase.id,
                details={
                    "purchase_number": purchase.purchase_number,
                    "before": previous_snapshot,
                    "after": updated_snapshot,
                },
                ip_address=ip_address,
            )

        db.commit()

        return get_purchase(
            db,
            business_id,
            purchase_id,
        )

    except Exception:
        db.rollback()
        raise


def delete_purchase(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> None:
    """Delete a draft purchase and record its details atomically."""

    try:
        purchase = purchase_repository.get_purchase_by_id_for_update(
            db,
            business_id,
            purchase_id,
        )

        if purchase is None:
            raise PurchaseNotFoundError(
                "Purchase not found."
            )

        if purchase.status != "Draft":
            raise PurchaseNotDeletableError(
                "Only draft purchases can be deleted."
            )

        if any(
            item.received_quantity > 0
            for item in purchase.items
        ):
            raise PurchaseNotDeletableError(
                "A purchase with received items cannot be deleted."
            )

        purchase_snapshot = _purchase_audit_snapshot(purchase)

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=actor_user_id,
            action="PURCHASE_DELETED",
            entity_type="Purchase",
            entity_id=purchase.id,
            details=purchase_snapshot,
            ip_address=ip_address,
        )

        purchase_repository.delete_purchase(
            db,
            purchase,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise


def receive_purchase(
    db: Session,
    business_id: UUID,
    purchase_id: UUID,
    received_by: UUID,
    receive_data: dict,
    *,
    ip_address: str | None = None,
) -> Purchase:
    """Receive purchase items and update inventory atomically."""

    try:
        purchase = purchase_repository.get_purchase_by_id_for_update(
            db,
            business_id,
            purchase_id,
        )

        if purchase is None:
            raise PurchaseNotFoundError(
                "Purchase not found."
            )

        if purchase.status == "Cancelled":
            raise PurchaseCancelledError(
                "Cancelled purchases cannot receive stock."
            )

        if purchase.status == "Received":
            raise PurchaseAlreadyCompletedError(
                "This purchase has already been fully received."
            )

        previous_status = purchase.status

        purchase_items = {
            item.id: item
            for item in purchase.items
        }

        requested_items = receive_data["items"]

        # Sort by product ID to reduce the risk of deadlocks
        # when different purchases receive overlapping products.
        requested_items = sorted(
            requested_items,
            key=lambda item: str(
                purchase_items[item["purchase_item_id"]].product_id
            )
            if item["purchase_item_id"] in purchase_items
            else str(item["purchase_item_id"]),
        )

        received_audit_items = []

        for received_item in requested_items:
            purchase_item_id = received_item["purchase_item_id"]

            purchase_item = purchase_items.get(
                purchase_item_id
            )

            if purchase_item is None:
                raise PurchaseItemNotFoundError(
                    "Purchase item not found in this purchase."
                )

            quantity_received = received_item[
                "quantity_received"
            ]

            remaining_quantity = (
                purchase_item.quantity
                - purchase_item.received_quantity
            )

            if quantity_received > remaining_quantity:
                raise PurchaseQuantityExceededError(
                    "Received quantity exceeds the outstanding quantity."
                )

            unit_cost = received_item.get("unit_cost")

            if unit_cost is None:
                unit_cost = purchase_item.unit_cost

            movement_notes = (
                f"Purchase {purchase.purchase_number} receipt"
            )

            additional_notes = receive_data.get("notes")

            if additional_notes:
                movement_notes += f": {additional_notes}"

            quantity_before = purchase_item.received_quantity

            try:
                inventory, movement = _perform_stock_movement(
                    db=db,
                    business_id=business_id,
                    product_id=purchase_item.product_id,
                    movement_type="IN",
                    quantity=quantity_received,
                    unit_cost=unit_cost,
                    created_by=received_by,
                    notes=movement_notes,
                    ip_address=ip_address,
                )

            except InventoryProductNotFoundError as exc:
                raise PurchaseProductNotFoundError(
                    "A product in this purchase was not found or is inactive."
                ) from exc

            movement.reference_type = "purchase"
            movement.reference_id = purchase.id

            purchase_item.received_quantity += quantity_received

            received_audit_items.append(
                {
                    "purchase_item_id": str(purchase_item.id),
                    "product_id": str(purchase_item.product_id),
                    "quantity_received": str(quantity_received),
                    "received_quantity_before": str(quantity_before),
                    "received_quantity_after": str(
                        purchase_item.received_quantity
                    ),
                    "unit_cost": str(unit_cost),
                    "stock_movement_id": str(movement.id),
                }
            )

            db.flush()

        all_received = all(
            item.received_quantity >= item.quantity
            for item in purchase.items
        )

        any_received = any(
            item.received_quantity > 0
            for item in purchase.items
        )

        if all_received:
            new_status = "Received"
        elif any_received:
            new_status = "Partially Received"
        else:
            new_status = "Draft"

        purchase_repository.update_purchase(
            db,
            purchase,
            {"status": new_status},
        )

        db.flush()

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=received_by,
            action="PURCHASE_RECEIVED",
            entity_type="Purchase",
            entity_id=purchase.id,
            details={
                "purchase_number": purchase.purchase_number,
                "previous_status": previous_status,
                "new_status": new_status,
                "items": received_audit_items,
                "notes": receive_data.get("notes"),
            },
            ip_address=ip_address,
        )

        db.commit()

        return get_purchase(
            db,
            business_id,
            purchase_id,
        )

    except Exception:
        db.rollback()
        raise
