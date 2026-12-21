import uuid
from decimal import Decimal

import pytest

from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.user import User
from app.services.inventory import (
    InsufficientStockError,
    adjust_stock,
    stock_in,
    stock_out,
)


@pytest.fixture
def create_business(db_session):
    def _create_business():
        business = Business(
            name=f"Audit Test Business {uuid.uuid4()}",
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
    def _create_user():
        user = User(
            full_name="Inventory Audit User",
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
    def _create_product(business):
        product = Product(
            business_id=business.id,
            name="Audit Test Product",
            sku=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            description="Product for inventory audit tests",
            unit_of_measure="piece",
            cost_price=Decimal("500.00"),
            selling_price=Decimal("850.00"),
            reorder_level=Decimal("5.000"),
            is_active=True,
        )
        db_session.add(product)
        db_session.flush()
        return product

    return _create_product


def get_inventory_audit_logs(db_session, action, inventory_id):
    return (
        db_session.query(AuditLog)
        .filter_by(
            action=action,
            entity_type="Inventory",
            entity_id=inventory_id,
        )
        .all()
    )


def test_stock_in_creates_audit_log(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    inventory, movement = stock_in(
        db=db_session,
        business_id=business.id,
        product_id=product.id,
        quantity=Decimal("20.000"),
        unit_cost=Decimal("500.00"),
        created_by=user.id,
        notes="Initial stock received",
        ip_address="192.0.2.10",
    )

    audit_logs = get_inventory_audit_logs(
        db_session, "STOCK_RECEIVED", inventory.id
    )

    assert len(audit_logs) == 1

    audit_log = audit_logs[0]

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id
    assert str(audit_log.ip_address) == "192.0.2.10"

    assert audit_log.details == {
        "product_id": str(product.id),
        "stock_movement_id": str(movement.id),
        "movement_type": "IN",
        "quantity": "20.000",
        "quantity_before": "0.000",
        "quantity_after": "20.000",
        "average_cost_before": "0.00",
        "average_cost_after": "500.00",
        "unit_cost": "500.00",
        "notes": "Initial stock received",
    }


def test_stock_out_creates_audit_log_with_quantity_changes(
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
        db=db_session,
        business_id=business.id,
        product_id=product.id,
        quantity=Decimal("5.000"),
        created_by=user.id,
        notes="Damaged stock removed",
    )

    audit_logs = get_inventory_audit_logs(
        db_session, "STOCK_REMOVED", inventory.id
    )

    assert len(audit_logs) == 1

    audit_log = audit_logs[0]

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["product_id"] == str(product.id)
    assert audit_log.details["stock_movement_id"] == str(movement.id)
    assert audit_log.details["movement_type"] == "OUT"
    assert audit_log.details["quantity_before"] == "20.000"
    assert audit_log.details["quantity_after"] == "15.000"
    assert audit_log.details["unit_cost"] == "500.00"
    assert audit_log.details["notes"] == "Damaged stock removed"


def test_stock_adjustment_creates_audit_log(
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

    inventory, movement = adjust_stock(
        db=db_session,
        business_id=business.id,
        product_id=product.id,
        adjustment_type="DECREASE",
        quantity=Decimal("3.000"),
        unit_cost=None,
        created_by=user.id,
        notes="Physical stock count correction",
    )

    audit_logs = get_inventory_audit_logs(
        db_session, "STOCK_ADJUSTED", inventory.id
    )

    assert len(audit_logs) == 1

    audit_log = audit_logs[0]

    assert audit_log.user_id == user.id
    assert audit_log.business_id == business.id
    assert audit_log.details["product_id"] == str(product.id)
    assert audit_log.details["stock_movement_id"] == str(movement.id)
    assert audit_log.details["movement_type"] == "ADJUSTMENT_OUT"
    assert audit_log.details["quantity"] == "3.000"
    assert audit_log.details["quantity_before"] == "10.000"
    assert audit_log.details["quantity_after"] == "7.000"
    assert audit_log.details["notes"] == "Physical stock count correction"


def test_failed_stock_operation_does_not_create_audit_log(
    db_session,
    create_business,
    create_user,
    create_product,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    inventory, _ = stock_in(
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
            "Attempted removal exceeding available stock",
        )

    audit_logs = (
        db_session.query(AuditLog)
        .filter_by(
            business_id=business.id,
            entity_type="Inventory",
            entity_id=inventory.id,
        )
        .all()
    )

    assert len(audit_logs) == 1
    assert audit_logs[0].action == "STOCK_RECEIVED"

    refreshed_inventory = db_session.get(Inventory, inventory.id)

    assert refreshed_inventory.quantity_on_hand == Decimal("5.000")
