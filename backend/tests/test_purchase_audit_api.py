
import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.stock_movement import StockMovement
from app.models.supplier import Supplier
from app.models.product import Product
from app.models.user import User


@pytest.fixture
def audit_user(db_session):
    user = User(
        full_name="Purchase Audit Test User",
        email=f"{uuid.uuid4()}@example.com",
        password_hash=hash_password("TestPassword123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def audit_business(db_session):
    business = Business(
        name=f"Purchase Audit Business {uuid.uuid4()}",
        business_type="Retail",
        country="Kenya",
        currency="KES",
        is_active=True,
    )
    db_session.add(business)
    db_session.flush()
    return business


@pytest.fixture
def audit_setup(db_session, audit_user, audit_business):
    membership = BusinessMembership(
        user_id=audit_user.id,
        business_id=audit_business.id,
        role="Owner",
        is_active=True,
    )
    db_session.add(membership)
    db_session.flush()

    supplier = Supplier(
        business_id=audit_business.id,
        name="Audit Test Supplier",
        email="audit@example.com",
        phone="+254712345678",
        address="Nairobi, Kenya",
    )
    db_session.add(supplier)

    product = Product(
        business_id=audit_business.id,
        name="Audit Test Product",
        sku=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        description="Product for purchase audit tests",
        unit_of_measure="piece",
        cost_price=Decimal("500.00"),
        selling_price=Decimal("850.00"),
        reorder_level=Decimal("5.000"),
        is_active=True,
    )
    db_session.add(product)
    db_session.flush()

    token = create_access_token(str(audit_user.id))

    headers = {
        "Authorization": f"Bearer {token}",
        "X-Business-ID": str(audit_business.id),
    }

    purchase_data = {
        "supplier_id": str(supplier.id),
        "purchase_number": f"PO-{uuid.uuid4().hex[:8].upper()}",
        "tax_amount": "160.00",
        "items": [
            {
                "product_id": str(product.id),
                "quantity": "10.000",
                "unit_cost": "500.00",
            }
        ],
    }

    return {
        "user": audit_user,
        "business": audit_business,
        "supplier": supplier,
        "product": product,
        "headers": headers,
        "purchase_data": purchase_data,
    }


@pytest.fixture
def create_audit_purchase(client, audit_setup):
    def _create():
        response = client.post(
            "/api/v1/purchases",
            headers=audit_setup["headers"],
            json=audit_setup["purchase_data"],
        )
        assert response.status_code == 201
        return response.json()

    return _create


def get_purchase_audit(db_session, action, purchase_id):
    return db_session.query(AuditLog).filter_by(
        action=action,
        entity_type="Purchase",
        entity_id=uuid.UUID(str(purchase_id)),
    ).one()


def test_purchase_creation_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_purchase,
):
    purchase = create_audit_purchase()

    audit = get_purchase_audit(
        db_session,
        "PURCHASE_CREATED",
        purchase["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id
    assert audit.entity_id == uuid.UUID(purchase["id"])
    assert audit.details is not None
    assert audit.details["purchase_number"] == purchase["purchase_number"]
    assert audit.details["supplier_id"] == str(
        audit_setup["supplier"].id
    )


def test_purchase_update_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_purchase,
):
    purchase = create_audit_purchase()

    response = client.patch(
        f"/api/v1/purchases/{purchase['id']}",
        headers=audit_setup["headers"],
        json={"tax_amount": "200.00"},
    )

    assert response.status_code == 200

    audit = get_purchase_audit(
        db_session,
        "PURCHASE_UPDATED",
        purchase["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id
    assert audit.details is not None
    assert "before" in audit.details
    assert "after" in audit.details
    assert audit.details["before"]["tax_amount"] == "160.00"
    assert audit.details["after"]["tax_amount"] == "200.00"


def test_purchase_deletion_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_purchase,
):
    purchase = create_audit_purchase()

    response = client.delete(
        f"/api/v1/purchases/{purchase['id']}",
        headers=audit_setup["headers"],
    )

    assert response.status_code == 204

    audit = get_purchase_audit(
        db_session,
        "PURCHASE_DELETED",
        purchase["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id
    assert audit.details is not None
    assert audit.details["purchase_number"] == purchase["purchase_number"]


def test_purchase_receiving_creates_purchase_and_stock_audit_logs(
    client,
    db_session,
    audit_setup,
    create_audit_purchase,
):
    purchase = create_audit_purchase()
    purchase_item = purchase["items"][0]

    response = client.post(
        f"/api/v1/purchases/{purchase['id']}/receive",
        headers=audit_setup["headers"],
        json={
            "items": [
                {
                    "purchase_item_id": purchase_item["id"],
                    "quantity_received": "10.000",
                }
            ],
            "notes": "Audit test delivery",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Received"

    purchase_audit = get_purchase_audit(
        db_session,
        "PURCHASE_RECEIVED",
        purchase["id"],
    )

    assert purchase_audit.business_id == audit_setup["business"].id
    assert purchase_audit.user_id == audit_setup["user"].id
    assert purchase_audit.details is not None

    stock_audits = db_session.query(AuditLog).filter_by(
        business_id=audit_setup["business"].id,
        user_id=audit_setup["user"].id,
        action="STOCK_RECEIVED",
    ).all()

    assert len(stock_audits) == 1

    movement = db_session.query(StockMovement).filter_by(
        business_id=audit_setup["business"].id,
        product_id=audit_setup["product"].id,
    ).one()

    assert movement.movement_type == "IN"
    assert movement.reference_id == uuid.UUID(purchase["id"])
