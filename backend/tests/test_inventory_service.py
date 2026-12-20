
from decimal import Decimal
import uuid

import pytest

from app.models.business import Business
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.models.user import User
from app.services.inventory import (
    InsufficientStockError,
    InventoryProductNotFoundError,
    adjust_stock,
    get_inventory,
    get_product_inventory,
    get_stock_movements,
    stock_in,
    stock_out,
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


def test_stock_in_creates_inventory_and_movement(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    inventory, movement = stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("20.000"),
        Decimal("500.00"),
        user.id,
        "Initial stock received",
    )

    assert inventory.product_id == product.id
    assert inventory.business_id == business.id
    assert inventory.quantity_on_hand == Decimal("20.000")
    assert inventory.average_cost == Decimal("500.00")

    assert movement.movement_type == "IN"
    assert movement.quantity == Decimal("20.000")
    assert movement.unit_cost == Decimal("500.00")
    assert movement.created_by == user.id
    assert movement.notes == "Initial stock received"


def test_stock_in_calculates_weighted_average_cost(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("10.000"),
        Decimal("100.00"),
        user.id,
    )

    inventory, movement = stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("10.000"),
        Decimal("120.00"),
        user.id,
    )

    assert inventory.quantity_on_hand == Decimal("20.000")
    assert inventory.average_cost == Decimal("110.00")
    assert movement.unit_cost == Decimal("120.00")


def test_stock_out_reduces_inventory_and_records_movement(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("20.000"),
        Decimal("500.00"),
        user.id,
    )

    inventory, movement = stock_out(
        db_session,
        business.id,
        product.id,
        Decimal("5.000"),
        user.id,
        "Stock sold",
    )

    assert inventory.quantity_on_hand == Decimal("15.000")
    assert inventory.average_cost == Decimal("500.00")

    assert movement.movement_type == "OUT"
    assert movement.quantity == Decimal("5.000")
    assert movement.unit_cost == Decimal("500.00")
    assert movement.notes == "Stock sold"


def test_stock_out_rejects_insufficient_stock(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("5.000"),
        Decimal("500.00"),
        user.id,
    )

    with pytest.raises(InsufficientStockError):
        stock_out(
            db_session,
            business.id,
            product.id,
            Decimal("10.000"),
            user.id,
        )

    inventory = get_product_inventory(
        db_session,
        business.id,
        product.id,
    )

    movements = get_stock_movements(
        db_session,
        business.id,
        product.id,
    )

    assert inventory.quantity_on_hand == Decimal("5.000")
    assert movements.total == 1
    assert len(movements.items) == 1
    assert movements.items[0].movement_type == "IN"


def test_stock_out_rejects_product_without_inventory(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    with pytest.raises(InsufficientStockError):
        stock_out(
            db_session,
            business.id,
            product.id,
            Decimal("1.000"),
            user.id,
        )

    assert get_product_inventory(
        db_session,
        business.id,
        product.id,
    ) is None

    movements = get_stock_movements(
        db_session,
        business.id,
        product.id,
    )

    assert movements.items == []
    assert movements.total == 0


def test_stock_adjustment_increase_uses_existing_average_cost(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("10.000"),
        Decimal("100.00"),
        user.id,
    )

    inventory, movement = adjust_stock(
        db_session,
        business.id,
        product.id,
        "INCREASE",
        Decimal("5.000"),
        None,
        user.id,
        "Physical count correction",
    )

    assert inventory.quantity_on_hand == Decimal("15.000")
    assert inventory.average_cost == Decimal("100.00")

    assert movement.movement_type == "ADJUSTMENT_IN"
    assert movement.quantity == Decimal("5.000")
    assert movement.unit_cost == Decimal("100.00")


def test_stock_adjustment_increase_uses_product_cost_when_empty(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()

    product = create_product(
        business,
        cost_price=Decimal("750.00"),
    )

    inventory, movement = adjust_stock(
        db_session,
        business.id,
        product.id,
        "INCREASE",
        Decimal("4.000"),
        None,
        user.id,
        "Opening stock correction",
    )

    assert inventory.quantity_on_hand == Decimal("4.000")
    assert inventory.average_cost == Decimal("750.00")
    assert movement.unit_cost == Decimal("750.00")


def test_stock_adjustment_increase_accepts_explicit_cost(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    inventory, movement = adjust_stock(
        db_session,
        business.id,
        product.id,
        "INCREASE",
        Decimal("5.000"),
        Decimal("600.00"),
        user.id,
        "Stock count correction with verified cost",
    )

    assert inventory.quantity_on_hand == Decimal("5.000")
    assert inventory.average_cost == Decimal("600.00")
    assert movement.unit_cost == Decimal("600.00")


def test_stock_adjustment_decrease_reduces_inventory(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("20.000"),
        Decimal("400.00"),
        user.id,
    )

    inventory, movement = adjust_stock(
        db_session,
        business.id,
        product.id,
        "DECREASE",
        Decimal("3.000"),
        None,
        user.id,
        "Damaged stock discovered",
    )

    assert inventory.quantity_on_hand == Decimal("17.000")
    assert inventory.average_cost == Decimal("400.00")

    assert movement.movement_type == "ADJUSTMENT_OUT"
    assert movement.quantity == Decimal("3.000")
    assert movement.unit_cost == Decimal("400.00")


def test_stock_adjustment_decrease_rejects_insufficient_stock(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("5.000"),
        Decimal("400.00"),
        user.id,
    )

    with pytest.raises(InsufficientStockError):
        adjust_stock(
            db_session,
            business.id,
            product.id,
            "DECREASE",
            Decimal("8.000"),
            None,
            user.id,
            "Incorrect stock count",
        )

    inventory = get_product_inventory(
        db_session,
        business.id,
        product.id,
    )

    assert inventory.quantity_on_hand == Decimal("5.000")

    movements = get_stock_movements(
        db_session,
        business.id,
        product.id,
    )

    assert len(movements.items) == 1
    assert movements.total == 1


def test_stock_operations_reject_product_from_another_business(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    another_business = create_business()

    user = create_user()
    product = create_product(business)

    with pytest.raises(InventoryProductNotFoundError):
        stock_in(
            db_session,
            another_business.id,
            product.id,
            Decimal("10.000"),
            Decimal("500.00"),
            user.id,
        )

    assert get_product_inventory(
        db_session,
        business.id,
        product.id,
    ) is None


def test_stock_operations_reject_inactive_product(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()

    product = create_product(
        business,
        is_active=False,
    )

    with pytest.raises(InventoryProductNotFoundError):
        stock_in(
            db_session,
            business.id,
            product.id,
            Decimal("10.000"),
            Decimal("500.00"),
            user.id,
        )

    assert get_product_inventory(
        db_session,
        business.id,
        product.id,
    ) is None


def test_inventory_listing_is_business_scoped(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    another_business = create_business()

    user = create_user()

    first_product = create_product(business)
    second_product = create_product(another_business)

    stock_in(
        db_session,
        business.id,
        first_product.id,
        Decimal("10.000"),
        Decimal("500.00"),
        user.id,
    )

    stock_in(
        db_session,
        another_business.id,
        second_product.id,
        Decimal("20.000"),
        Decimal("700.00"),
        user.id,
    )

    first_inventory = get_inventory(
        db_session,
        business.id,
    )

    assert len(first_inventory) == 1
    assert first_inventory[0].product_id == first_product.id


def test_stock_movement_history_supports_filtering_and_pagination(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("10.000"),
        Decimal("500.00"),
        user.id,
    )

    stock_in(
        db_session,
        business.id,
        product.id,
        Decimal("5.000"),
        Decimal("600.00"),
        user.id,
    )

    stock_out(
        db_session,
        business.id,
        product.id,
        Decimal("2.000"),
        user.id,
    )

    all_movements = get_stock_movements(
        db_session,
        business.id,
        product.id,
    )

    limited_movements = get_stock_movements(
        db_session,
        business.id,
        product.id,
        page=1,
        page_size=2,
    )

    next_movements = get_stock_movements(
        db_session,
        business.id,
        product.id,
        page=2,
        page_size=2,
    )

    assert all_movements.total == 3
    assert all_movements.pages == 1
    assert len(all_movements.items) == 3

    assert limited_movements.total == 3
    assert limited_movements.page == 1
    assert limited_movements.page_size == 2
    assert limited_movements.pages == 2
    assert len(limited_movements.items) == 2

    assert next_movements.total == 3
    assert next_movements.page == 2
    assert len(next_movements.items) == 1

    first_page_ids = {
        movement.id for movement in limited_movements.items
    }
    second_page_ids = {
        movement.id for movement in next_movements.items
    }

    assert first_page_ids.isdisjoint(second_page_ids)

    assert all(
        movement.business_id == business.id
        for movement in all_movements.items
    )
