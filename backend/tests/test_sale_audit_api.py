import uuid
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.user import User


@pytest.fixture
def audit_user(db_session):
    user = User(
        full_name="Sales Audit Test User",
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
        name=f"Sales Audit Business {uuid.uuid4()}",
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

    product = Product(
        business_id=audit_business.id,
        name="Sales Audit Test Product",
        sku=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        description="Product for sales audit tests",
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

    sale_data = {
        "sale_number": f"SALE-{uuid.uuid4().hex[:8].upper()}",
        "sale_source": "MANUAL",
        "discount_amount": "0.00",
        "tax_amount": "0.00",
        "items": [
            {
                "product_id": str(product.id),
                "quantity": "1.000",
                "discount_amount": "0.00",
                "tax_amount": "0.00",
            }
        ],
    }

    return {
        "user": audit_user,
        "business": audit_business,
        "product": product,
        "headers": headers,
        "sale_data": sale_data,
    }


@pytest.fixture
def create_audit_sale(client, audit_setup):
    def _create():
        response = client.post(
            "/api/v1/sales",
            headers=audit_setup["headers"],
            json=audit_setup["sale_data"],
        )

        assert response.status_code == 201, response.text

        return response.json()

    return _create


def get_sale_audit(
    db_session,
    action,
    sale_id,
):
    return db_session.query(AuditLog).filter_by(
        action=action,
        entity_type="Sale",
        entity_id=uuid.UUID(str(sale_id)),
    ).one()


def test_sale_creation_creates_audit_log(
    db_session,
    audit_setup,
    create_audit_sale,
):
    sale = create_audit_sale()

    audit = get_sale_audit(
        db_session,
        "SALE_CREATED",
        sale["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id
    assert audit.entity_id == uuid.UUID(sale["id"])

    assert audit.details is not None
    assert audit.details["sale_number"] == sale["sale_number"]
    assert audit.details["status"] == "Draft"
    assert audit.details["payment_status"] == "Unpaid"
    assert len(audit.details["items"]) == 1

    assert audit.details["items"][0]["product_id"] == str(
        audit_setup["product"].id
    )


def test_sale_update_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_sale,
):
    sale = create_audit_sale()

    response = client.patch(
        f"/api/v1/sales/{sale['id']}",
        headers=audit_setup["headers"],
        json={"discount_amount": "25.00"},
    )

    assert response.status_code == 200, response.text

    audit = get_sale_audit(
        db_session,
        "SALE_UPDATED",
        sale["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id

    assert audit.details is not None
    assert "before" in audit.details
    assert "after" in audit.details

    assert audit.details["before"]["discount_amount"] == "0.00"
    assert audit.details["after"]["discount_amount"] == "25.00"


def test_sale_item_replacement_records_correct_audit_snapshots(
    client,
    db_session,
    audit_setup,
    create_audit_sale,
):
    sale = create_audit_sale()

    replacement_product = Product(
        business_id=audit_setup["business"].id,
        name="Replacement Audit Product",
        sku=f"REPL-{uuid.uuid4().hex[:8].upper()}",
        description="Replacement product for sales audit test",
        unit_of_measure="piece",
        cost_price=Decimal("300.00"),
        selling_price=Decimal("600.00"),
        reorder_level=Decimal("5.000"),
        is_active=True,
    )
    db_session.add(replacement_product)
    db_session.flush()

    response = client.patch(
        f"/api/v1/sales/{sale['id']}",
        headers=audit_setup["headers"],
        json={
            "items": [
                {
                    "product_id": str(replacement_product.id),
                    "quantity": "2.000",
                    "discount_amount": "0.00",
                    "tax_amount": "0.00",
                }
            ]
        },
    )

    assert response.status_code == 200, response.text

    audit = get_sale_audit(
        db_session,
        "SALE_UPDATED",
        sale["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id

    before_items = audit.details["before"]["items"]
    after_items = audit.details["after"]["items"]

    assert len(before_items) == 1
    assert len(after_items) == 1

    assert before_items[0]["product_id"] == str(
        audit_setup["product"].id
    )

    assert after_items[0]["product_id"] == str(
        replacement_product.id
    )

    assert after_items[0]["quantity"] == "2.000"


def test_sale_deletion_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_sale,
):
    sale = create_audit_sale()

    response = client.delete(
        f"/api/v1/sales/{sale['id']}",
        headers=audit_setup["headers"],
    )

    assert response.status_code == 204, response.text

    audit = get_sale_audit(
        db_session,
        "SALE_DELETED",
        sale["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id

    assert audit.details is not None
    assert audit.details["sale_number"] == sale["sale_number"]
    assert audit.details["status"] == "Draft"
    assert len(audit.details["items"]) == 1


def test_sale_completion_creates_sale_and_stock_audit_logs(
    client,
    db_session,
    audit_setup,
    create_audit_sale,
):
    sale = create_audit_sale()

    inventory = Inventory(
        business_id=audit_setup["business"].id,
        product_id=audit_setup["product"].id,
        quantity_on_hand=Decimal("10.000"),
        average_cost=Decimal("500.00"),
    )
    db_session.add(inventory)
    db_session.flush()

    response = client.post(
        f"/api/v1/sales/{sale['id']}/complete",
        headers=audit_setup["headers"],
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "Completed"

    sale_audit = get_sale_audit(
        db_session,
        "SALE_COMPLETED",
        sale["id"],
    )

    assert sale_audit.business_id == audit_setup["business"].id
    assert sale_audit.user_id == audit_setup["user"].id

    assert sale_audit.details is not None
    assert sale_audit.details["before"]["status"] == "Draft"
    assert sale_audit.details["after"]["status"] == "Completed"

    stock_audit = db_session.query(AuditLog).filter_by(
        business_id=audit_setup["business"].id,
        user_id=audit_setup["user"].id,
        action="STOCK_REMOVED",
        entity_type="Inventory",
        entity_id=inventory.id,
    ).one()

    assert stock_audit.details["product_id"] == str(
        audit_setup["product"].id
    )
    assert stock_audit.details["quantity_before"] == "10.000"
    assert stock_audit.details["quantity_after"] == "9.000"


def test_sale_payment_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_sale,
):
    sale = create_audit_sale()

    inventory = Inventory(
        business_id=audit_setup["business"].id,
        product_id=audit_setup["product"].id,
        quantity_on_hand=Decimal("10.000"),
        average_cost=Decimal("500.00"),
    )
    db_session.add(inventory)
    db_session.flush()

    completion_response = client.post(
        f"/api/v1/sales/{sale['id']}/complete",
        headers=audit_setup["headers"],
    )

    assert completion_response.status_code == 200, (
        completion_response.text
    )

    payment_response = client.post(
        f"/api/v1/sales/{sale['id']}/payments",
        headers=audit_setup["headers"],
        json={
            "amount": "850.00",
            "payment_method": "Cash",
            "transaction_reference": "AUDIT-PAYMENT-001",
        },
    )

    assert payment_response.status_code == 200, payment_response.text
    assert payment_response.json()["payment_status"] == "Paid"

    payment = payment_response.json()["payments"][0]

    audit = db_session.query(AuditLog).filter_by(
        action="SALE_PAYMENT_RECORDED",
        entity_type="Payment",
        entity_id=uuid.UUID(payment["id"]),
    ).one()

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id

    assert audit.details["sale_id"] == sale["id"]
    assert audit.details["sale_number"] == sale["sale_number"]
    assert audit.details["amount"] == "850.00"
    assert audit.details["payment_method"] == "Cash"
    assert (
        audit.details["transaction_reference"]
        == "AUDIT-PAYMENT-001"
    )
    assert audit.details["payment_status_before"] == "Unpaid"
    assert audit.details["payment_status_after"] == "Paid"