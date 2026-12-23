
import uuid
from decimal import Decimal

import pytest

from sqlalchemy.exc import IntegrityError

from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.purchase import Purchase
from app.models.purchase_item import PurchaseItem
from app.models.stock_movement import StockMovement
from app.models.supplier import Supplier
from app.models.user import User
from app.services.purchase import (
    PurchaseAlreadyCompletedError,
    PurchaseCancelledError,
    PurchaseItemNotFoundError,
    PurchaseNotDeletableError,
    PurchaseNotEditableError,
    PurchaseNotFoundError,
    PurchaseNumberConflictError,
    PurchaseProductNotFoundError,
    PurchaseQuantityExceededError,
    PurchaseSupplierNotFoundError,
    create_purchase,
    delete_purchase,
    get_purchase,
    get_purchases,
    receive_purchase,
    update_purchase,
)


@pytest.fixture
def create_business(db_session):
    """Create a test business."""

    def _create_business():
        business = Business(
            name=f"Test Business {uuid.uuid4()}",
            business_type="Retail",
            country="Kenya",
            currency="KES",
            is_active=True,
        )

        db_session.add(business)
        db_session.flush()

        return business

    return _create_business


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Test User",
            email=f"{uuid.uuid4()}@stockpilot.test",
            password_hash="test-password-hash",
            is_active=True,
        )

        db_session.add(user)
        db_session.flush()

        return user

    return _create_user


@pytest.fixture
def create_supplier(db_session):
    """Create a supplier for a specific business."""

    def _create_supplier(business):
        supplier = Supplier(
            business_id=business.id,
            name="Nairobi Electronics Ltd",
            email="sales@example.com",
            phone="+254712345678",
            address="Nairobi, Kenya",
        )

        db_session.add(supplier)
        db_session.flush()

        return supplier

    return _create_supplier


@pytest.fixture
def create_product(db_session):
    """Create a product for a specific business."""

    def _create_product(business, **overrides):
        data = {
            "name": "Wireless Mouse",
            "sku": f"WM-{uuid.uuid4().hex[:8].upper()}",
            "description": "Wireless computer mouse",
            "unit_of_measure": "piece",
            "cost_price": Decimal("500.00"),
            "selling_price": Decimal("850.00"),
            "reorder_level": Decimal("5.000"),
            "is_active": True,
        }

        data.update(overrides)

        product = Product(
            business_id=business.id,
            **data,
        )

        db_session.add(product)
        db_session.flush()

        return product

    return _create_product


@pytest.fixture
def purchase_data():
    """Provide valid purchase creation data."""

    def _purchase_data(supplier, product, **overrides):
        data = {
            "supplier_id": supplier.id,
            "purchase_number": (
                f"PO-{uuid.uuid4().hex[:8].upper()}"
            ),
            "tax_amount": Decimal("160.00"),
            "items": [
                {
                    "product_id": product.id,
                    "quantity": Decimal("10.000"),
                    "unit_cost": Decimal("500.00"),
                }
            ],
        }

        data.update(overrides)

        return data

    return _purchase_data


def test_create_purchase_successfully(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    assert purchase.id is not None
    assert purchase.business_id == business.id
    assert purchase.supplier_id == supplier.id
    assert purchase.created_by == user.id
    assert purchase.status == "Draft"

    assert purchase.subtotal == Decimal("5000.00")
    assert purchase.tax_amount == Decimal("160.00")
    assert purchase.total_amount == Decimal("5160.00")

    assert len(purchase.items) == 1
    assert purchase.items[0].product_id == product.id
    assert purchase.items[0].quantity == Decimal("10.000")
    assert purchase.items[0].unit_cost == Decimal("500.00")
    assert purchase.items[0].line_total == Decimal("5000.00")

    # Creating a purchase must not automatically add stock.
    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).first()

    assert inventory is None


def test_create_purchase_rejects_duplicate_purchase_number(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    data = purchase_data(supplier, product)

    create_purchase(
        db_session,
        business.id,
        user.id,
        data,
    )

    with pytest.raises(PurchaseNumberConflictError):
        create_purchase(
            db_session,
            business.id,
            user.id,
            data,
        )


def test_create_purchase_rejects_supplier_from_another_business(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    another_business = create_business()

    user = create_user()
    foreign_supplier = create_supplier(another_business)
    product = create_product(business)

    with pytest.raises(PurchaseSupplierNotFoundError):
        create_purchase(
            db_session,
            business.id,
            user.id,
            purchase_data(foreign_supplier, product),
        )


def test_create_purchase_rejects_product_from_another_business(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    another_business = create_business()

    user = create_user()
    supplier = create_supplier(business)
    foreign_product = create_product(another_business)

    with pytest.raises(PurchaseProductNotFoundError):
        create_purchase(
            db_session,
            business.id,
            user.id,
            purchase_data(supplier, foreign_product),
        )


def test_get_purchase_rejects_nonexistent_purchase(
    db_session,
    create_business,
):
    business = create_business()

    with pytest.raises(PurchaseNotFoundError):
        get_purchase(
            db_session,
            business.id,
            uuid.uuid4(),
        )


def test_purchase_listing_is_business_scoped(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    another_business = create_business()
    user = create_user()

    supplier = create_supplier(business)
    product = create_product(business)

    foreign_supplier = create_supplier(another_business)
    foreign_product = create_product(another_business)

    first_purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    second_purchase = create_purchase(
        db_session,
        another_business.id,
        user.id,
        purchase_data(foreign_supplier, foreign_product),
    )

    result = get_purchases(
        db_session,
        business.id,
    )

    assert result.total == 1
    assert result.page == 1
    assert result.page_size == 20
    assert result.pages == 1
    assert len(result.items) == 1
    assert result.items[0].id == first_purchase.id
    assert result.items[0].id != second_purchase.id


def test_update_draft_purchase_successfully(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)

    first_product = create_product(business)
    second_product = create_product(
        business,
        name="USB Keyboard",
        sku=f"KB-{uuid.uuid4().hex[:8].upper()}",
    )

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, first_product),
    )

    updated_purchase = update_purchase(
        db_session,
        business.id,
        purchase.id,
        {
            "items": [
                {
                    "product_id": second_product.id,
                    "quantity": Decimal("5.000"),
                    "unit_cost": Decimal("800.00"),
                }
            ],
            "tax_amount": Decimal("200.00"),
        },
        actor_user_id=user.id,
    )


def test_update_purchase_tax_only_preserves_subtotal(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    updated_purchase = update_purchase(
        db_session,
        business.id,
        purchase.id,
        {"tax_amount": Decimal("300.00")},
        actor_user_id=user.id,
    )

    assert updated_purchase.subtotal == Decimal("5000.00")
    assert updated_purchase.tax_amount == Decimal("300.00")
    assert updated_purchase.total_amount == Decimal("5300.00")


def test_update_purchase_items_only_preserves_tax(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)

    first_product = create_product(business)
    second_product = create_product(
        business,
        name="USB Keyboard",
        sku=f"KB-{uuid.uuid4().hex[:8].upper()}",
    )

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, first_product),
    )

    updated_purchase = update_purchase(
        db_session,
        business.id,
        purchase.id,
        {
            "items": [
                {
                    "product_id": second_product.id,
                    "quantity": Decimal("5.000"),
                    "unit_cost": Decimal("800.00"),
                }
            ]
        },
        actor_user_id=user.id,
    )

    assert updated_purchase.subtotal == Decimal("4000.00")
    assert updated_purchase.tax_amount == Decimal("160.00")
    assert updated_purchase.total_amount == Decimal("4160.00")

    assert len(updated_purchase.items) == 1
    assert updated_purchase.items[0].product_id == second_product.id
    assert updated_purchase.items[0].line_total == Decimal("4000.00")


def test_received_purchase_cannot_be_edited(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase.status = "Received"
    db_session.flush()

    with pytest.raises(PurchaseNotEditableError):
        update_purchase(
            db_session,
            business.id,
            purchase.id,
            {"tax_amount": Decimal("100.00")},
            actor_user_id=user.id,
        )


def test_delete_draft_purchase_successfully(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase_id = purchase.id

    delete_purchase(
        db_session,
        business.id,
        purchase_id,
        actor_user_id=user.id,
    )

    assert db_session.get(Purchase, purchase_id) is None

    remaining_items = db_session.query(PurchaseItem).filter_by(
        purchase_id=purchase_id,
    ).all()

    assert remaining_items == []


def test_received_purchase_cannot_be_deleted(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase.status = "Partially Received"
    db_session.flush()

    with pytest.raises(PurchaseNotDeletableError):
        delete_purchase(
            db_session,
            business.id,
            purchase.id,
            actor_user_id=user.id,
        )


def test_receive_purchase_updates_inventory_and_records_movement(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase_item = purchase.items[0]

    received_purchase = receive_purchase(
        db_session,
        business.id,
        purchase.id,
        user.id,
        {
            "items": [
                {
                    "purchase_item_id": purchase_item.id,
                    "quantity_received": Decimal("10.000"),
                }
            ],
            "notes": "Initial delivery",
        },
    )

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    movement = db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert inventory.quantity_on_hand == Decimal("10.000")
    assert inventory.average_cost == Decimal("500.00")

    assert received_purchase.status == "Received"
    assert received_purchase.items[0].received_quantity == Decimal("10.000")

    assert movement.movement_type == "IN"
    assert movement.quantity == Decimal("10.000")
    assert movement.unit_cost == Decimal("500.00")
    assert movement.reference_type == "purchase"
    assert movement.reference_id == purchase.id


def test_receive_purchase_supports_partial_deliveries(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase_item = purchase.items[0]

    first_receipt = receive_purchase(
        db_session,
        business.id,
        purchase.id,
        user.id,
        {
            "items": [
                {
                    "purchase_item_id": purchase_item.id,
                    "quantity_received": Decimal("4.000"),
                }
            ],
        },
    )

    assert first_receipt.status == "Partially Received"
    assert first_receipt.items[0].received_quantity == Decimal("4.000")

    second_receipt = receive_purchase(
        db_session,
        business.id,
        purchase.id,
        user.id,
        {
            "items": [
                {
                    "purchase_item_id": purchase_item.id,
                    "quantity_received": Decimal("6.000"),
                }
            ],
        },
    )

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    movements = db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).all()

    assert second_receipt.status == "Received"
    assert second_receipt.items[0].received_quantity == Decimal("10.000")
    assert inventory.quantity_on_hand == Decimal("10.000")
    assert len(movements) == 2


def test_receive_purchase_calculates_weighted_average_cost(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase_item = purchase.items[0]

    receive_purchase(
        db_session,
        business.id,
        purchase.id,
        user.id,
        {
            "items": [
                {
                    "purchase_item_id": purchase_item.id,
                    "quantity_received": Decimal("5.000"),
                    "unit_cost": Decimal("600.00"),
                }
            ],
        },
    )

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert inventory.quantity_on_hand == Decimal("5.000")
    assert inventory.average_cost == Decimal("600.00")


def test_receive_purchase_rejects_excess_quantity(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase_item = purchase.items[0]

    with pytest.raises(PurchaseQuantityExceededError):
        receive_purchase(
            db_session,
            business.id,
            purchase.id,
            user.id,
            {
                "items": [
                    {
                        "purchase_item_id": purchase_item.id,
                        "quantity_received": Decimal("11.000"),
                    }
                ],
            },
        )

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).first()

    assert inventory is None

    assert db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).count() == 0

    preserved_purchase = get_purchase(
        db_session,
        business.id,
        purchase.id,
    )

    assert preserved_purchase.status == "Draft"
    assert preserved_purchase.items[0].received_quantity == Decimal("0.000")


def test_receive_purchase_rejects_item_from_another_purchase(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)

    first_product = create_product(business)
    second_product = create_product(
        business,
        name="USB Keyboard",
        sku=f"KB-{uuid.uuid4().hex[:8].upper()}",
    )

    first_purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, first_product),
    )

    second_purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, second_product),
    )

    foreign_item_id = second_purchase.items[0].id

    with pytest.raises(PurchaseItemNotFoundError):
        receive_purchase(
            db_session,
            business.id,
            first_purchase.id,
            user.id,
            {
                "items": [
                    {
                        "purchase_item_id": foreign_item_id,
                        "quantity_received": Decimal("1.000"),
                    }
                ],
            },
        )

    assert first_purchase.status == "Draft"


def test_completed_purchase_cannot_receive_more_stock(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase_item = purchase.items[0]

    receive_purchase(
        db_session,
        business.id,
        purchase.id,
        user.id,
        {
            "items": [
                {
                    "purchase_item_id": purchase_item.id,
                    "quantity_received": Decimal("10.000"),
                }
            ],
        },
    )

    with pytest.raises(PurchaseAlreadyCompletedError):
        receive_purchase(
            db_session,
            business.id,
            purchase.id,
            user.id,
            {
                "items": [
                    {
                        "purchase_item_id": purchase_item.id,
                        "quantity_received": Decimal("1.000"),
                    }
                ],
            },
        )

    inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert inventory.quantity_on_hand == Decimal("10.000")


def test_purchase_receiving_is_business_scoped(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    another_business = create_business()

    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    with pytest.raises(PurchaseNotFoundError):
        receive_purchase(
            db_session,
            another_business.id,
            purchase.id,
            user.id,
            {
                "items": [
                    {
                        "purchase_item_id": purchase.items[0].id,
                        "quantity_received": Decimal("1.000"),
                    }
                ],
            },
        )

    assert db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).first() is None


def test_cancelled_purchase_cannot_receive_stock(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase.status = "Cancelled"
    db_session.commit()

    with pytest.raises(PurchaseCancelledError):
        receive_purchase(
            db_session,
            business.id,
            purchase.id,
            user.id,
            {
                "items": [
                    {
                        "purchase_item_id": purchase.items[0].id,
                        "quantity_received": Decimal("1.000"),
                    }
                ],
            },
        )

    preserved_purchase = get_purchase(
        db_session,
        business.id,
        purchase.id,
    )

    assert preserved_purchase.status == "Cancelled"
    assert preserved_purchase.items[0].received_quantity == Decimal("0.000")

    assert db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).first() is None

    assert db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).count() == 0


def test_receive_purchase_rolls_back_all_items_when_later_item_fails(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)

    first_product = create_product(
        business,
        name="Wireless Mouse",
    )

    second_product = create_product(
        business,
        name="USB Keyboard",
        sku=f"KB-{uuid.uuid4().hex[:8].upper()}",
    )

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(
            supplier,
            first_product,
            items=[
                {
                    "product_id": first_product.id,
                    "quantity": Decimal("10.000"),
                    "unit_cost": Decimal("500.00"),
                },
                {
                    "product_id": second_product.id,
                    "quantity": Decimal("5.000"),
                    "unit_cost": Decimal("800.00"),
                },
            ],
        ),
    )

    first_item = next(
        item for item in purchase.items
        if item.product_id == first_product.id
    )

    second_item = next(
        item for item in purchase.items
        if item.product_id == second_product.id
    )

    # Capture the audit count after purchase creation.
    # The purchase creation audit record must remain.
    initial_audit_count = db_session.query(AuditLog).filter_by(
        business_id=business.id,
    ).count()

    # The first item is valid. The second exceeds its ordered quantity.
    with pytest.raises(PurchaseQuantityExceededError):
        receive_purchase(
            db_session,
            business.id,
            purchase.id,
            user.id,
            {
                "items": [
                    {
                        "purchase_item_id": first_item.id,
                        "quantity_received": Decimal("5.000"),
                    },
                    {
                        "purchase_item_id": second_item.id,
                        "quantity_received": Decimal("6.000"),
                    },
                ],
            },
        )

    preserved_purchase = get_purchase(
        db_session,
        business.id,
        purchase.id,
    )

    assert preserved_purchase.status == "Draft"

    for item in preserved_purchase.items:
        assert item.received_quantity == Decimal("0.000")

    for product in (first_product, second_product):
        inventory = db_session.query(Inventory).filter_by(
            business_id=business.id,
            product_id=product.id,
        ).first()

        assert inventory is None

        movement_count = db_session.query(StockMovement).filter_by(
            business_id=business.id,
            product_id=product.id,
        ).count()

        assert movement_count == 0

    # No stock movements from the failed receipt should survive.
    assert db_session.query(StockMovement).filter_by(
        business_id=business.id,
        reference_type="purchase",
        reference_id=purchase.id,
    ).count() == 0

    # No audit records from the failed receipt should survive.
    assert db_session.query(AuditLog).filter_by(
        business_id=business.id,
    ).count() == initial_audit_count


def test_cancelled_purchase_does_not_create_stock_movements(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    purchase.status = "Cancelled"
    db_session.flush()

    with pytest.raises(PurchaseCancelledError):
        receive_purchase(
            db_session,
            business.id,
            purchase.id,
            user.id,
            {
                "items": [
                    {
                        "purchase_item_id": purchase.items[0].id,
                        "quantity_received": Decimal("2.000"),
                    }
                ],
            },
        )

    assert db_session.query(StockMovement).filter_by(
        business_id=business.id,
        reference_type="purchase",
        reference_id=purchase.id,
    ).count() == 0


def test_create_purchase_handles_database_duplicate_purchase_number(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
    monkeypatch,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    existing_purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, product),
    )

    # Simulate a race condition: the initial duplicate check misses
    # the existing purchase, but the database catches the duplicate.
    monkeypatch.setattr(
        "app.services.purchase.purchase_repository.get_purchase_by_number",
        lambda *args, **kwargs: None,
    )

    duplicate_data = purchase_data(
        supplier,
        product,
        purchase_number=existing_purchase.purchase_number,
    )

    with pytest.raises(PurchaseNumberConflictError):
        create_purchase(
            db_session,
            business.id,
            user.id,
            duplicate_data,
        )


def test_create_purchase_does_not_hide_other_integrity_errors(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
    monkeypatch,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)
    product = create_product(business)

    def raise_unrelated_integrity_error(*args, **kwargs):
        raise IntegrityError(
            "INSERT INTO purchases",
            {},
            Exception("Unrelated database constraint violation"),
        )

    monkeypatch.setattr(
        "app.services.purchase.purchase_repository.create_purchase",
        raise_unrelated_integrity_error,
    )

    with pytest.raises(IntegrityError):
        create_purchase(
            db_session,
            business.id,
            user.id,
            purchase_data(supplier, product),
        )
def test_update_purchase_audit_records_replacement_items(
    db_session,
    create_business,
    create_user,
    create_supplier,
    create_product,
    purchase_data,
):
    business = create_business()
    user = create_user()
    supplier = create_supplier(business)

    first_product = create_product(business)
    second_product = create_product(
        business,
        name="USB Keyboard",
        sku=f"KB-{uuid.uuid4().hex[:8].upper()}",
    )

    purchase = create_purchase(
        db_session,
        business.id,
        user.id,
        purchase_data(supplier, first_product),
    )

    update_purchase(
        db_session,
        business.id,
        purchase.id,
        {
            "items": [
                {
                    "product_id": second_product.id,
                    "quantity": Decimal("5.000"),
                    "unit_cost": Decimal("800.00"),
                }
            ]
        },
        actor_user_id=user.id,
    )

    audit_log = db_session.query(AuditLog).filter_by(
        business_id=business.id,
        action="PURCHASE_UPDATED",
        entity_id=purchase.id,
    ).one()

    after_items = audit_log.details["after"]["items"]

    assert len(after_items) == 1
    assert after_items[0]["product_id"] == str(second_product.id)
    assert after_items[0]["quantity"] == "5.000"
    assert after_items[0]["unit_cost"] == "800.00"