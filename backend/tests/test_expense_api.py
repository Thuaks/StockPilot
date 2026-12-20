
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.business import Business
from app.models.business_membership import BusinessMembership
from app.models.expense import Expense
from app.models.user import User


@pytest.fixture
def create_user(db_session):
    """Create a test user."""

    def _create_user():
        user = User(
            full_name="Expense Test User",
            email=f"{uuid.uuid4()}@example.com",
            password_hash=hash_password("TestPassword123"),
            is_active=True,
        )

        db_session.add(user)
        db_session.flush()

        return user

    return _create_user


@pytest.fixture
def create_business(db_session):
    """Create a test business."""

    def _create_business():
        business = Business(
            name=f"Expense Test Business {uuid.uuid4()}",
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
def create_membership(db_session):
    """Create a membership with a specified business role."""

    def _create_membership(user, business, role="Owner"):
        membership = BusinessMembership(
            user_id=user.id,
            business_id=business.id,
            role=role,
            is_active=True,
        )

        db_session.add(membership)
        db_session.flush()

        return membership

    return _create_membership


@pytest.fixture
def authenticated_headers():
    """Generate authentication and business context headers."""

    def _headers(user, business):
        token = create_access_token(str(user.id))

        return {
            "Authorization": f"Bearer {token}",
            "X-Business-ID": str(business.id),
        }

    return _headers


@pytest.fixture
def expense_data():
    """Provide valid expense creation data."""

    def _expense_data(**overrides):
        data = {
            "category": "Transport",
            "description": "Business delivery expenses",
            "amount": "1500.00",
            "expense_date": "2026-12-15",
            "payment_method": "Cash",
        }

        data.update(overrides)

        return data

    return _expense_data


@pytest.fixture
def create_expense(db_session):
    """Create an expense directly in the database."""

    def _create_expense(
        business,
        user,
        **overrides,
    ):
        data = {
            "business_id": business.id,
            "created_by": user.id,
            "category": "Transport",
            "description": "Test expense",
            "amount": Decimal("1500.00"),
            "expense_date": date(2026, 12, 15),
            "payment_method": "Cash",
        }

        data.update(overrides)

        expense = Expense(**data)
        db_session.add(expense)
        db_session.flush()

        return expense

    return _create_expense


def test_owner_can_create_expense(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    expense_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
        json=expense_data(),
    )

    assert response.status_code == 201
    assert response.json()["category"] == "Transport"
    assert response.json()["amount"] == "1500.00"
    assert response.json()["business_id"] == str(business.id)
    assert response.json()["created_by"] == str(user.id)


def test_business_member_can_list_expenses(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_expense(business, user)

    response = client.get(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["category"] == "Transport"


def test_business_member_can_retrieve_expense(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    expense = create_expense(business, user)

    response = client.get(
        f"/api/v1/expenses/{expense.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(expense.id)
    assert response.json()["category"] == "Transport"


def test_owner_can_update_expense(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    expense = create_expense(business, user)

    response = client.patch(
        f"/api/v1/expenses/{expense.id}",
        headers=authenticated_headers(user, business),
        json={
            "category": "Utilities",
            "amount": "2500.00",
        },
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Utilities"
    assert response.json()["amount"] == "2500.00"


def test_owner_can_delete_expense(
    client,
    db_session,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    expense = create_expense(business, user)
    expense_id = expense.id

    response = client.delete(
        f"/api/v1/expenses/{expense_id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 204

    deleted_expense = db_session.get(Expense, expense_id)
    assert deleted_expense is None


def test_manager_can_create_expense(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    expense_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Manager")

    response = client.post(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
        json=expense_data(),
    )

    assert response.status_code == 201


def test_staff_can_view_but_cannot_create_expenses(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    expense_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    headers = authenticated_headers(user, business)

    list_response = client.get(
        "/api/v1/expenses",
        headers=headers,
    )

    create_response = client.post(
        "/api/v1/expenses",
        headers=headers,
        json=expense_data(),
    )

    assert list_response.status_code == 200
    assert create_response.status_code == 403


def test_staff_cannot_update_expense(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    expense = create_expense(business, user)

    response = client.patch(
        f"/api/v1/expenses/{expense.id}",
        headers=authenticated_headers(user, business),
        json={"category": "Unauthorized"},
    )

    assert response.status_code == 403


def test_staff_cannot_delete_expense(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business, role="Staff")

    expense = create_expense(business, user)

    response = client.delete(
        f"/api/v1/expenses/{expense.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 403


def test_business_cannot_access_another_business_expense(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    expense = create_expense(another_business, user)

    response = client.get(
        f"/api/v1/expenses/{expense.id}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_expense_list_only_returns_selected_business_expenses(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    another_business = create_business()

    create_membership(user, business)

    create_expense(business, user, category="Transport")
    create_expense(another_business, user, category="Utilities")

    response = client.get(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["category"] == "Transport"


def test_nonexistent_expense_returns_404(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.get(
        f"/api/v1/expenses/{uuid.uuid4()}",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 404


def test_expense_list_can_filter_by_category(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_expense(business, user, category="Transport")
    create_expense(business, user, category="Utilities")

    response = client.get(
        "/api/v1/expenses?category=Transport",
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["category"] == "Transport"


def test_expense_list_can_filter_by_date_range(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_expense(
        business,
        user,
        expense_date=date(2026, 12, 10),
    )
    create_expense(
        business,
        user,
        expense_date=date(2026, 12, 15),
    )
    create_expense(
        business,
        user,
        expense_date=date(2026, 12, 20),
    )

    response = client.get(
        "/api/v1/expenses",
        params={
            "start_date": "2026-12-12",
            "end_date": "2026-12-18",
        },
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["expense_date"] == "2026-12-15"


def test_expense_list_supports_pagination(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    create_expense(
        business,
        user,
        expense_date=date(2026, 12, 10),
    )
    create_expense(
        business,
        user,
        expense_date=date(2026, 12, 15),
    )
    create_expense(
        business,
        user,
        expense_date=date(2026, 12, 20),
    )

    response = client.get(
        "/api/v1/expenses",
        params={"page": 2, "page_size": 1},
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["total"] == 3
    assert data["page"] == 2
    assert data["page_size"] == 1
    assert data["pages"] == 3
    assert data["items"][0]["expense_date"] == "2026-12-15"


def test_expense_list_rejects_invalid_date_range(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.get(
        "/api/v1/expenses",
        params={
            "start_date": "2026-12-20",
            "end_date": "2026-12-10",
        },
        headers=authenticated_headers(user, business),
    )

    assert response.status_code == 422


def test_expense_creation_rejects_invalid_payment_method(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    expense_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
        json=expense_data(payment_method="Bitcoin"),
    )

    assert response.status_code == 422


def test_expense_creation_rejects_zero_amount(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    expense_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
        json=expense_data(amount="0.00"),
    )

    assert response.status_code == 422


def test_expense_creation_requires_category(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
        json={
            "amount": "1500.00",
            "expense_date": "2026-12-15",
            "payment_method": "Cash",
        },
    )

    assert response.status_code == 422


def test_expense_creation_rejects_blank_category(
    client,
    create_user,
    create_business,
    create_membership,
    authenticated_headers,
    expense_data,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    response = client.post(
        "/api/v1/expenses",
        headers=authenticated_headers(user, business),
        json=expense_data(category="   "),
    )

    assert response.status_code == 422


def test_expense_update_can_clear_description(
    client,
    create_user,
    create_business,
    create_membership,
    create_expense,
    authenticated_headers,
):
    user = create_user()
    business = create_business()
    create_membership(user, business)

    expense = create_expense(business, user)

    response = client.patch(
        f"/api/v1/expenses/{expense.id}",
        headers=authenticated_headers(user, business),
        json={"description": None},
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


def test_expense_endpoints_require_authentication(
    client,
    create_business,
):
    business = create_business()

    response = client.get(
        "/api/v1/expenses",
        headers={"X-Business-ID": str(business.id)},
    )

    assert response.status_code == 401
