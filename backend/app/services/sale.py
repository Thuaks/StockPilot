
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.sale import Sale
from app.repositories import customer as customer_repository
from app.repositories import product as product_repository
from app.repositories import sale as sale_repository
from app.schemas.pagination import PaginatedResponse
from app.schemas.sale import SaleResponse
from app.services.audit import create_audit_log
from app.services.inventory import (
    InsufficientStockError,
    InventoryProductNotFoundError,
    _perform_stock_movement,
)


CENT = Decimal("0.01")
ZERO = Decimal("0.00")
SALE_NUMBER_CONSTRAINT = "uq_sales_business_sale_number"


def _is_sale_number_unique_violation(exc: IntegrityError) -> bool:
    """Check whether an integrity error is caused by a duplicate sale number."""

    diagnostics = getattr(exc.orig, "diag", None)

    constraint_name = getattr(
        diagnostics,
        "constraint_name",
        None,
    )

    return constraint_name == SALE_NUMBER_CONSTRAINT


class SaleNotFoundError(Exception):
    """Raised when a sale does not exist in a business."""


class SaleNumberConflictError(Exception):
    """Raised when a sale number already exists in a business."""


class SaleCustomerNotFoundError(Exception):
    """Raised when a customer does not belong to the business."""


class SaleProductNotFoundError(Exception):
    """Raised when a product does not exist or is inactive."""


class SaleNotEditableError(Exception):
    """Raised when a sale cannot be edited."""


class SaleNotDeletableError(Exception):
    """Raised when a sale cannot be deleted."""


class SaleNotCompletableError(Exception):
    """Raised when a sale cannot be completed."""


class SaleAlreadyCompletedError(Exception):
    """Raised when attempting to complete an already completed sale."""


class SaleDiscountExceededError(Exception):
    """Raised when discounts exceed the sale's subtotal."""


class SalePaymentNotAllowedError(Exception):
    """Raised when a payment cannot be recorded for a sale."""


class SaleOverpaymentError(Exception):
    """Raised when a payment exceeds the outstanding balance."""


class SaleInsufficientStockError(Exception):
    """Raised when there is insufficient stock to complete a sale."""


def _money(value: Decimal) -> Decimal:
    """Round a monetary value to two decimal places."""

    return value.quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


def _serialize_sale_snapshot(sale: Sale) -> dict:
    """Build a JSON-safe snapshot of a sale and its items."""

    return {
        "sale_number": sale.sale_number,
        "customer_id": (
            str(sale.customer_id)
            if sale.customer_id is not None
            else None
        ),
        "sale_source": sale.sale_source,
        "status": sale.status,
        "payment_status": sale.payment_status,
        "subtotal": str(sale.subtotal),
        "discount_amount": str(sale.discount_amount),
        "tax_amount": str(sale.tax_amount),
        "total_amount": str(sale.total_amount),
        "items": [
            {
                "product_id": str(item.product_id),
                "product_name": item.product_name,
                "sku": item.sku,
                "quantity": str(item.quantity),
                "unit_price": str(item.unit_price),
                "unit_cost": str(item.unit_cost),
                "discount_amount": str(item.discount_amount),
                "tax_amount": str(item.tax_amount),
                "line_total": str(item.line_total),
            }
            for item in sale.items
        ],
    }


def _validate_customer(
    db: Session,
    business_id: UUID,
    customer_id: UUID | None,
) -> None:
    """Confirm that a customer belongs to the business."""

    if customer_id is None:
        return

    customer = customer_repository.get_customer_by_id(
        db,
        business_id,
        customer_id,
    )

    if customer is None:
        raise SaleCustomerNotFoundError(
            "Customer not found in this business."
        )


def _get_products(
    db: Session,
    business_id: UUID,
    items: list[dict],
) -> dict[UUID, object]:
    """Retrieve active products and validate business ownership."""

    products = {}

    for item in items:
        product_id = item["product_id"]

        if product_id in products:
            continue

        product = product_repository.get_product_by_id(
            db,
            business_id,
            product_id,
        )

        if product is None:
            raise SaleProductNotFoundError(
                "A product was not found or is inactive."
            )

        products[product_id] = product

    return products


def _calculate_item_amounts(
    quantity: Decimal,
    unit_price: Decimal,
    discount_amount: Decimal,
    tax_amount: Decimal,
) -> tuple[Decimal, Decimal]:
    """Calculate an item's gross amount and final line total."""

    gross_amount = _money(quantity * unit_price)

    if discount_amount > gross_amount:
        raise SaleDiscountExceededError(
            "An item discount cannot exceed its gross amount."
        )

    line_total = _money(
        gross_amount - discount_amount + tax_amount
    )

    return gross_amount, line_total


def _calculate_sale_totals(
    items: list[dict],
    sale_discount: Decimal,
    sale_tax: Decimal,
) -> dict:
    """Calculate aggregate sale totals from item amounts."""

    subtotal = ZERO
    item_discounts = ZERO
    item_taxes = ZERO

    for item in items:
        gross_amount, _ = _calculate_item_amounts(
            quantity=item["quantity"],
            unit_price=item["unit_price"],
            discount_amount=item["discount_amount"],
            tax_amount=item["tax_amount"],
        )

        subtotal += gross_amount
        item_discounts += item["discount_amount"]
        item_taxes += item["tax_amount"]

    subtotal = _money(subtotal)

    discount_amount = _money(
        item_discounts + sale_discount
    )

    tax_amount = _money(
        item_taxes + sale_tax
    )

    if discount_amount > subtotal:
        raise SaleDiscountExceededError(
            "The total discount cannot exceed the sale subtotal."
        )

    total_amount = _money(
        subtotal - discount_amount + tax_amount
    )

    return {
        "subtotal": subtotal,
        "discount_amount": discount_amount,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
    }


def _prepare_sale_items(
    db: Session,
    business_id: UUID,
    items: list[dict],
) -> list[dict]:
    """Build sale item data using trusted product prices."""

    products = _get_products(
        db,
        business_id,
        items,
    )

    prepared_items = []

    for item in items:
        product = products[item["product_id"]]

        quantity = item["quantity"]
        unit_price = product.selling_price
        unit_cost = product.cost_price

        discount_amount = item.get(
            "discount_amount",
            ZERO,
        )

        tax_amount = item.get(
            "tax_amount",
            ZERO,
        )

        _, line_total = _calculate_item_amounts(
            quantity,
            unit_price,
            discount_amount,
            tax_amount,
        )

        prepared_items.append(
            {
                "product_id": product.id,
                "product_name": product.name,
                "product_description": product.description,
                "sku": product.sku,
                "quantity": quantity,
                "unit_price": unit_price,
                "unit_cost": unit_cost,
                "discount_amount": discount_amount,
                "tax_amount": tax_amount,
                "line_total": line_total,
            }
        )

    return prepared_items


def _replace_sale_items(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
    existing_items: list,
    prepared_items: list[dict],
) -> list:
    """Replace all items belonging to a draft sale."""

    sale_repository.delete_sale_items(
        db,
        existing_items,
    )

    replacement_items = []

    for item in prepared_items:
        new_item = sale_repository.create_sale_item(
            db=db,
            business_id=business_id,
            sale_id=sale_id,
            product_id=item["product_id"],
            product_name=item["product_name"],
            product_description=item["product_description"],
            sku=item["sku"],
            quantity=item["quantity"],
            unit_price=item["unit_price"],
            unit_cost=item["unit_cost"],
            discount_amount=item["discount_amount"],
            tax_amount=item["tax_amount"],
            line_total=item["line_total"],
        )

        replacement_items.append(new_item)

    return replacement_items


def get_sales(
    db: Session,
    business_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[SaleResponse]:
    """Retrieve paginated sales belonging to a business."""

    sales, total = sale_repository.get_sales(
        db,
        business_id,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[SaleResponse].create(
        items=sales,
        total=total,
        page=page,
        page_size=page_size,
    )


def get_sale(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
) -> Sale:
    """Retrieve a sale belonging to a business."""

    sale = sale_repository.get_sale_by_id(
        db,
        business_id,
        sale_id,
    )

    if sale is None:
        raise SaleNotFoundError(
            "Sale not found."
        )

    return sale


def create_sale(
    db: Session,
    business_id: UUID,
    created_by: UUID,
    sale_data: dict,
    *,
    ip_address: str | None = None,
) -> Sale:
    """Create a draft sale without deducting inventory."""

    try:
        customer_id = sale_data.get("customer_id")
        sale_number = sale_data["sale_number"]
        sale_source = sale_data.get(
            "sale_source",
            "MANUAL",
        )

        sale_discount = sale_data.get(
            "discount_amount",
            ZERO,
        )

        sale_tax = sale_data.get(
            "tax_amount",
            ZERO,
        )

        _validate_customer(
            db,
            business_id,
            customer_id,
        )

        existing_sale = sale_repository.get_sale_by_number(
            db,
            business_id,
            sale_number,
        )

        if existing_sale is not None:
            raise SaleNumberConflictError(
                "A sale with this number already exists."
            )

        prepared_items = _prepare_sale_items(
            db,
            business_id,
            sale_data["items"],
        )

        totals = _calculate_sale_totals(
            prepared_items,
            sale_discount,
            sale_tax,
        )

        sale = sale_repository.create_sale(
            db=db,
            business_id=business_id,
            sale_number=sale_number,
            created_by=created_by,
            customer_id=customer_id,
            sale_source=sale_source,
            discount_amount=totals["discount_amount"],
            tax_amount=totals["tax_amount"],
        )

        for item in prepared_items:
            sale_repository.create_sale_item(
                db=db,
                business_id=business_id,
                sale_id=sale.id,
                product_id=item["product_id"],
                product_name=item["product_name"],
                product_description=item["product_description"],
                sku=item["sku"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                unit_cost=item["unit_cost"],
                discount_amount=item["discount_amount"],
                tax_amount=item["tax_amount"],
                line_total=item["line_total"],
            )

        sale_repository.update_sale(
            db,
            sale,
            totals,
        )

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=created_by,
            action="SALE_CREATED",
            entity_type="Sale",
            entity_id=sale.id,
            details=_serialize_sale_snapshot(sale),
            ip_address=ip_address,
        )

        db.commit()

        return get_sale(
            db,
            business_id,
            sale.id,
        )

    except IntegrityError as exc:
        db.rollback()

        if _is_sale_number_unique_violation(exc):
            raise SaleNumberConflictError(
                "A sale with this number already exists."
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def update_sale(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
    update_data: dict,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Sale:
    """Update a draft sale and optionally replace its items."""

    try:
        sale = sale_repository.get_sale_by_id_for_update(
            db,
            business_id,
            sale_id,
        )

        if sale is None:
            raise SaleNotFoundError(
                "Sale not found."
            )

        if sale.status != "Draft":
            raise SaleNotEditableError(
                "Only draft sales can be edited."
            )

        before_snapshot = _serialize_sale_snapshot(sale)

        if "customer_id" in update_data:
            _validate_customer(
                db,
                business_id,
                update_data["customer_id"],
            )

        existing_item_discounts = sum(
            (item.discount_amount for item in sale.items),
            ZERO,
        )

        existing_item_taxes = sum(
            (item.tax_amount for item in sale.items),
            ZERO,
        )

        sale_discount = update_data.get(
            "discount_amount",
            _money(
                sale.discount_amount - existing_item_discounts
            ),
        )

        sale_tax = update_data.get(
            "tax_amount",
            _money(
                sale.tax_amount - existing_item_taxes
            ),
        )

        if "items" in update_data and update_data["items"] is not None:
            prepared_items = _prepare_sale_items(
                db,
                business_id,
                update_data["items"],
            )

            item_totals = _calculate_sale_totals(
                prepared_items,
                sale_discount,
                sale_tax,
            )

            sale.items = _replace_sale_items(
                db,
                business_id,
                sale.id,
                sale.items,
                prepared_items,
           )

        else:
            prepared_items = [
                {
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "discount_amount": item.discount_amount,
                    "tax_amount": item.tax_amount,
                }
                for item in sale.items
            ]

            item_totals = _calculate_sale_totals(
                prepared_items,
                sale_discount,
                sale_tax,
            )

        fields_to_update = {
            **item_totals,
        }

        for field in (
            "customer_id",
            "sale_source",
        ):
            if field in update_data:
                fields_to_update[field] = update_data[field]

        sale_repository.update_sale(
            db,
            sale,
            fields_to_update,
        )

        after_snapshot = _serialize_sale_snapshot(sale)

        if before_snapshot != after_snapshot:
            create_audit_log(
                db=db,
                business_id=business_id,
                user_id=actor_user_id,
                action="SALE_UPDATED",
                entity_type="Sale",
                entity_id=sale.id,
                details={
                    "before": before_snapshot,
                    "after": after_snapshot,
                },
                ip_address=ip_address,
            )

        db.commit()

        return get_sale(
            db,
            business_id,
            sale_id,
        )

    except Exception:
        db.rollback()
        raise


def delete_sale(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> None:
    """Delete a draft sale."""

    try:
        sale = sale_repository.get_sale_by_id_for_update(
            db,
            business_id,
            sale_id,
        )

        if sale is None:
            raise SaleNotFoundError(
                "Sale not found."
            )

        if sale.status != "Draft":
            raise SaleNotDeletableError(
                "Only draft sales can be deleted."
            )

        if sale.payments:
            raise SaleNotDeletableError(
                "A sale with payment records cannot be deleted."
            )

        snapshot = _serialize_sale_snapshot(sale)

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=actor_user_id,
            action="SALE_DELETED",
            entity_type="Sale",
            entity_id=sale.id,
            details=snapshot,
            ip_address=ip_address,
        )

        sale_repository.delete_sale(
            db,
            sale,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise


def complete_sale(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
    completed_by: UUID,
    *,
    ip_address: str | None = None,
) -> Sale:
    """Complete a sale and deduct inventory atomically."""

    try:
        sale = sale_repository.get_sale_by_id_for_update(
            db,
            business_id,
            sale_id,
        )

        if sale is None:
            raise SaleNotFoundError(
                "Sale not found."
            )

        if sale.status == "Completed":
            raise SaleAlreadyCompletedError(
                "This sale has already been completed."
            )

        if sale.status != "Draft":
            raise SaleNotCompletableError(
                "Only draft sales can be completed."
            )

        if not sale.items:
            raise SaleNotCompletableError(
                "A sale must contain at least one item."
            )

        before_snapshot = _serialize_sale_snapshot(sale)

        ordered_items = sorted(
            sale.items,
            key=lambda item: str(item.product_id),
        )

        for item in ordered_items:
            try:
                inventory, movement = _perform_stock_movement(
                    db=db,
                    business_id=business_id,
                    product_id=item.product_id,
                    movement_type="OUT",
                    quantity=item.quantity,
                    unit_cost=None,
                    created_by=completed_by,
                    notes=f"Sale {sale.sale_number}",
                    ip_address=ip_address,
                )

            except InventoryProductNotFoundError as exc:
                raise SaleProductNotFoundError(
                    "A product in this sale was not found or is inactive."
                ) from exc

            except InsufficientStockError as exc:
                raise SaleInsufficientStockError(
                    str(exc)
                ) from exc

            movement.reference_type = "sale"
            movement.reference_id = sale.id

        fields_to_update = {
            "status": "Completed",
        }

        if sale.total_amount == ZERO:
            fields_to_update["payment_status"] = "Paid"

        sale_repository.update_sale(
            db,
            sale,
            fields_to_update,
        )

        after_snapshot = _serialize_sale_snapshot(sale)

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=completed_by,
            action="SALE_COMPLETED",
            entity_type="Sale",
            entity_id=sale.id,
            details={
                "before": before_snapshot,
                "after": after_snapshot,
            },
            ip_address=ip_address,
        )

        db.commit()

        return get_sale(
            db,
            business_id,
            sale_id,
        )

    except Exception:
        db.rollback()
        raise


def record_payment(
    db: Session,
    business_id: UUID,
    sale_id: UUID,
    payment_data: dict,
    *,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> Sale:
    """Record a completed payment against a completed sale."""

    try:
        sale = sale_repository.get_sale_by_id_for_update(
            db,
            business_id,
            sale_id,
        )

        if sale is None:
            raise SaleNotFoundError(
                "Sale not found."
            )

        if sale.status != "Completed":
            raise SalePaymentNotAllowedError(
                "Payments can only be recorded for completed sales."
            )

        if sale.total_amount <= ZERO:
            raise SalePaymentNotAllowedError(
                "A zero-value sale does not require payment."
            )

        amount = payment_data["amount"]

        completed_amount = sum(
            (
                payment.amount
                for payment in sale.payments
                if payment.status == "Completed"
            ),
            ZERO,
        )

        outstanding_amount = _money(
            sale.total_amount - completed_amount
        )

        if amount > outstanding_amount:
            raise SaleOverpaymentError(
                f"Payment exceeds the outstanding balance of {outstanding_amount}."
            )

        payment = sale_repository.create_payment(
            db=db,
            business_id=business_id,
            sale_id=sale.id,
            amount=amount,
            payment_method=payment_data["payment_method"],
            transaction_reference=payment_data.get(
                "transaction_reference"
            ),
            status="Completed",
        )

        new_paid_amount = _money(
            completed_amount + amount
        )

        if new_paid_amount >= sale.total_amount:
            payment_status = "Paid"
        elif new_paid_amount > ZERO:
            payment_status = "Partially Paid"
        else:
            payment_status = "Unpaid"

        previous_payment_status = sale.payment_status

        sale_repository.update_sale(
            db,
            sale,
            {
                "payment_status": payment_status,
            },
        )

        create_audit_log(
            db=db,
            business_id=business_id,
            user_id=actor_user_id,
            action="SALE_PAYMENT_RECORDED",
            entity_type="Payment",
            entity_id=payment.id,
            details={
                "sale_id": str(sale.id),
                "sale_number": sale.sale_number,
                "amount": str(payment.amount),
                "payment_method": payment.payment_method,
                "transaction_reference": payment.transaction_reference,
                "payment_status_before": previous_payment_status,
                "payment_status_after": payment_status,
            },
            ip_address=ip_address,
        )

        db.commit()

        return get_sale(
            db,
            business_id,
            sale_id,
        )

    except Exception:
        db.rollback()
        raise
