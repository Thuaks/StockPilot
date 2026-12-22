
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.user import User


@pytest.fixture
def audit_user(db_session):
    user = User(
        full_name="Expense Audit Test User",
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
        name=f"Expense Audit Business {uuid.uuid4()}",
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

    token = create_access_token(str(audit_user.id))

    headers = {
        "Authorization": f"Bearer {token}",
        "X-Business-ID": str(audit_business.id),
    }

    expense_data = {
        "category": "Transport",
        "description": "Business delivery transport",
        "amount": "1500.00",
        "expense_date": date.today().isoformat(),
        "payment_method": "M-Pesa",
    }

    return {
        "user": audit_user,
        "business": audit_business,
        "headers": headers,
        "expense_data": expense_data,
    }


@pytest.fixture
def create_audit_expense(client, audit_setup):
    def _create():
        response = client.post(
            "/api/v1/expenses",
            headers=audit_setup["headers"],
            json=audit_setup["expense_data"],
        )
        assert response.status_code == 201
        return response.json()

    return _create


def get_expense_audit(db_session, action, expense_id):
    return db_session.query(AuditLog).filter_by(
        action=action,
        entity_type="Expense",
        entity_id=uuid.UUID(str(expense_id)),
    ).one()


def test_expense_creation_creates_audit_log(
    db_session,
    audit_setup,
    create_audit_expense,
):
    expense = create_audit_expense()

    audit = get_expense_audit(
        db_session,
        "EXPENSE_CREATED",
        expense["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id
    assert audit.entity_id == uuid.UUID(expense["id"])
    assert audit.details is not None
    assert audit.details["category"] == expense["category"]
    assert audit.details["description"] == expense["description"]
    assert audit.details["amount"] == "1500.00"
    assert audit.details["payment_method"] == "M-Pesa"


def test_expense_update_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_expense,
):
    expense = create_audit_expense()

    response = client.patch(
        f"/api/v1/expenses/{expense['id']}",
        headers=audit_setup["headers"],
        json={"amount": "2000.00"},
    )

    assert response.status_code == 200

    audit = get_expense_audit(
        db_session,
        "EXPENSE_UPDATED",
        expense["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id
    assert audit.details is not None
    assert "before" in audit.details
    assert "after" in audit.details
    assert audit.details["before"]["amount"] == "1500.00"
    assert audit.details["after"]["amount"] == "2000.00"


def test_expense_deletion_creates_audit_log(
    client,
    db_session,
    audit_setup,
    create_audit_expense,
):
    expense = create_audit_expense()

    response = client.delete(
        f"/api/v1/expenses/{expense['id']}",
        headers=audit_setup["headers"],
    )

    assert response.status_code == 204

    audit = get_expense_audit(
        db_session,
        "EXPENSE_DELETED",
        expense["id"],
    )

    assert audit.business_id == audit_setup["business"].id
    assert audit.user_id == audit_setup["user"].id
    assert audit.details is not None
    assert audit.details["category"] == expense["category"]
    assert audit.details["amount"] == "1500.00"
