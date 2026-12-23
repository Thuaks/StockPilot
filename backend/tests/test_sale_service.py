
import uuid
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.customer import Customer
from app.models.inventory import Inventory
from app.models.payment import Payment
from app.models.product import Product
from app.models.sale import Sale
from app.models.sale_item import SaleItem
from app.models.stock_movement import StockMovement
from app.models.user import User
from app.services.sale import (
    SaleAlreadyCompletedError,
    SaleCustomerNotFoundError,
    SaleDiscountExceededError,
    SaleInsufficientStockError,
    SaleNotCompletableError,
    SaleNotDeletableError,
    SaleNotEditableError,
    SaleNotFoundError,
    SaleNumberConflictError,
    SaleOverpaymentError,
    SalePaymentNotAllowedError,
    SaleProductNotFoundError,
    complete_sale,
    create_sale,
    delete_sale,
    get_sale,
    get_sales,
    record_payment,
    update_sale,
)


@pytest.fixture
def create_business(db_session):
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
def create_customer(db_session):
    def _create_customer(business):
        customer = Customer(
            business_id=business.id,
            name="John Kamau",
            email=f"{uuid.uuid4()}@example.com",
            phone="+254712345678",
        )

        db_session.add(customer)
        db_session.flush()

        return customer

    return _create_customer


@pytest.fixture
def sale_data():
    def _sale_data(product, **overrides):
        data = {
            "sale_number": f"SALE-{uuid.uuid4().hex[:8].upper()}",
            "sale_source": "MANUAL",
            "items": [
                {
                    "product_id": product.id,
                    "quantity": Decimal("2.000"),
                    "discount_amount": Decimal("0.00"),
                    "tax_amount": Decimal("0.00"),
                }
            ],
        }

        data.update(overrides)

        return data

    return _sale_data


def add_stock(
    db_session,
    business,
    product,
    quantity,
    average_cost=Decimal("500.00"),
):
    inventory = Inventory(
        business_id=business.id,
        product_id=product.id,
        quantity_on_hand=quantity,
        average_cost=average_cost,
    )

    db_session.add(inventory)
    db_session.flush()

    return inventory


def test_create_sale_successfully(
    db_session,
    create_business,
    create_user,
    create_product,
    create_customer,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)
    customer = create_customer(business)

    data = sale_data(
        product,
        customer_id=customer.id,
        sale_source="POS",
        discount_amount=Decimal("50.00"),
        tax_amount=Decimal("100.00"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        data,
    )

    assert sale.id is not None
    assert sale.business_id == business.id
    assert sale.customer_id == customer.id
    assert sale.created_by == user.id
    assert sale.sale_source == "POS"
    assert sale.status == "Draft"

    assert sale.subtotal == Decimal("1700.00")
    assert sale.discount_amount == Decimal("50.00")
    assert sale.tax_amount == Decimal("100.00")
    assert sale.total_amount == Decimal("1750.00")

    assert len(sale.items) == 1

    item = sale.items[0]

    assert item.product_id == product.id
    assert item.product_name == product.name
    assert item.sku == product.sku
    assert item.quantity == Decimal("2.000")
    assert item.unit_price == Decimal("850.00")
    assert item.unit_cost == Decimal("500.00")
    assert item.line_total == Decimal("1700.00")

    # Creating a draft sale must not deduct inventory.
    assert db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).first() is None


def test_create_sale_calculates_fractional_quantity_correctly(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(
        business,
        selling_price=Decimal("10.00"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(
            product,
            items=[
                {
                    "product_id": product.id,
                    "quantity": Decimal("0.125"),
                    "discount_amount": Decimal("0.00"),
                    "tax_amount": Decimal("0.00"),
                }
            ],
        ),
    )

    assert sale.subtotal == Decimal("1.25")
    assert sale.total_amount == Decimal("1.25")
    assert sale.items[0].quantity == Decimal("0.125")
    assert sale.items[0].line_total == Decimal("1.25")


def test_create_sale_rounds_half_cent_using_round_half_up(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(
        business,
        selling_price=Decimal("5.00"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(
            product,
            items=[
                {
                    "product_id": product.id,
                    "quantity": Decimal("0.001"),
                    "discount_amount": Decimal("0.00"),
                    "tax_amount": Decimal("0.00"),
                }
            ],
        ),
    )

    assert sale.subtotal == Decimal("0.01")
    assert sale.total_amount == Decimal("0.01")
    assert sale.items[0].line_total == Decimal("0.01")


def test_create_sale_rejects_duplicate_sale_number(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    data = sale_data(product)

    create_sale(db_session, business.id, user.id, data)

    with pytest.raises(SaleNumberConflictError):
        create_sale(db_session, business.id, user.id, data)


def test_create_sale_rejects_customer_from_another_business(
    db_session,
    create_business,
    create_user,
    create_product,
    create_customer,
    sale_data,
):
    business = create_business()
    another_business = create_business()

    user = create_user()
    product = create_product(business)
    foreign_customer = create_customer(another_business)

    with pytest.raises(SaleCustomerNotFoundError):
        create_sale(
            db_session,
            business.id,
            user.id,
            sale_data(
                product,
                customer_id=foreign_customer.id,
            ),
        )


def test_create_sale_rejects_product_from_another_business(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    another_business = create_business()

    user = create_user()
    foreign_product = create_product(another_business)

    with pytest.raises(SaleProductNotFoundError):
        create_sale(
            db_session,
            business.id,
            user.id,
            sale_data(foreign_product),
        )


def test_create_sale_rejects_discount_exceeding_subtotal(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    with pytest.raises(SaleDiscountExceededError):
        create_sale(
            db_session,
            business.id,
            user.id,
            sale_data(
                product,
                discount_amount=Decimal("2000.00"),
            ),
        )


def test_get_sale_rejects_nonexistent_sale(
    db_session,
    create_business,
):
    business = create_business()

    with pytest.raises(SaleNotFoundError):
        get_sale(
            db_session,
            business.id,
            uuid.uuid4(),
        )


def test_sale_listing_is_business_scoped(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    another_business = create_business()
    user = create_user()

    product = create_product(business)
    foreign_product = create_product(another_business)

    first_sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    second_sale = create_sale(
        db_session,
        another_business.id,
        user.id,
        sale_data(foreign_product),
    )

    result = get_sales(db_session, business.id)

    assert result.total == 1
    assert result.page == 1
    assert result.page_size == 20
    assert result.pages == 1

    assert len(result.items) == 1
    assert result.items[0].id == first_sale.id
    assert result.items[0].id != second_sale.id


def test_update_draft_sale_successfully(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()

    first_product = create_product(business)

    second_product = create_product(
        business,
        name="USB Keyboard",
        sku=f"KB-{uuid.uuid4().hex[:8].upper()}",
        selling_price=Decimal("1200.00"),
        cost_price=Decimal("700.00"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(first_product),
    )

    updated_sale = update_sale(
        db_session,
        business.id,
        sale.id,
        {
            "items": [
                {
                    "product_id": second_product.id,
                    "quantity": Decimal("3.000"),
                    "discount_amount": Decimal("100.00"),
                    "tax_amount": Decimal("200.00"),
                }
            ],
            "discount_amount": Decimal("50.00"),
            "tax_amount": Decimal("100.00"),
        },
        actor_user_id=user.id,
    )

    assert updated_sale.subtotal == Decimal("3600.00")
    assert updated_sale.discount_amount == Decimal("150.00")
    assert updated_sale.tax_amount == Decimal("300.00")
    assert updated_sale.total_amount == Decimal("3750.00")

    assert len(updated_sale.items) == 1

    item = updated_sale.items[0]

    assert item.product_id == second_product.id
    assert item.quantity == Decimal("3.000")
    assert item.unit_price == Decimal("1200.00")
    assert item.unit_cost == Decimal("700.00")
    assert item.line_total == Decimal("3700.00")


def test_update_sale_without_replacing_items_preserves_totals(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(
            product,
            items=[
                {
                    "product_id": product.id,
                    "quantity": Decimal("2.000"),
                    "discount_amount": Decimal("20.00"),
                    "tax_amount": Decimal("10.00"),
                }
            ],
            discount_amount=Decimal("30.00"),
            tax_amount=Decimal("40.00"),
        ),
    )

    updated_sale = update_sale(
        db_session,
        business.id,
        sale.id,
        {
            "tax_amount": Decimal("50.00"),
        },
        actor_user_id=user.id,
    )

    assert updated_sale.subtotal == Decimal("1700.00")
    assert updated_sale.discount_amount == Decimal("50.00")
    assert updated_sale.tax_amount == Decimal("60.00")
    assert updated_sale.total_amount == Decimal("1710.00")


def test_completed_sale_cannot_be_edited(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    sale.status = "Completed"
    db_session.flush()

    with pytest.raises(SaleNotEditableError):
        update_sale(
            db_session,
            business.id,
            sale.id,
            {
                "tax_amount": Decimal("100.00"),
            },
            actor_user_id=user.id,
        )


def test_delete_draft_sale_successfully(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    sale_id = sale.id

    delete_sale(
        db_session,
        business.id,
        sale_id,
        actor_user_id=user.id,
    )

    assert db_session.get(Sale, sale_id) is None

    assert db_session.query(SaleItem).filter_by(
        sale_id=sale_id,
    ).count() == 0


def test_completed_sale_cannot_be_deleted(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    sale.status = "Completed"
    db_session.flush()

    with pytest.raises(SaleNotDeletableError):
        delete_sale(
            db_session,
            business.id,
            sale.id,
            actor_user_id=user.id,
        )


def test_complete_sale_deducts_inventory_and_records_movement(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    inventory = add_stock(
        db_session,
        business,
        product,
        Decimal("10.000"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    completed_sale = complete_sale(
        db_session,
        business.id,
        sale.id,
        user.id,
    )

    db_session.refresh(inventory)

    movement = db_session.query(StockMovement).filter_by(
        business_id=business.id,
        product_id=product.id,
    ).one()

    assert completed_sale.status == "Completed"
    assert inventory.quantity_on_hand == Decimal("8.000")

    assert movement.movement_type == "OUT"
    assert movement.quantity == Decimal("2.000")
    assert movement.unit_cost == Decimal("500.00")
    assert movement.reference_type == "sale"
    assert movement.reference_id == sale.id


def test_complete_sale_rejects_insufficient_stock_atomically(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()

    first_product = create_product(business)

    second_product = create_product(
        business,
        name="USB Keyboard",
        sku=f"KB-{uuid.uuid4().hex[:8].upper()}",
    )

    add_stock(
        db_session,
        business,
        first_product,
        Decimal("10.000"),
    )

    add_stock(
        db_session,
        business,
        second_product,
        Decimal("1.000"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(
            first_product,
            items=[
                {
                    "product_id": first_product.id,
                    "quantity": Decimal("2.000"),
                },
                {
                    "product_id": second_product.id,
                    "quantity": Decimal("5.000"),
                },
            ],
        ),
    )

    initial_audit_count = db_session.query(AuditLog).filter_by(
        business_id=business.id,
    ).count()

    with pytest.raises(SaleInsufficientStockError):
        complete_sale(
            db_session,
            business.id,
            sale.id,
            user.id,
        )

    first_inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=first_product.id,
    ).one()

    second_inventory = db_session.query(Inventory).filter_by(
        business_id=business.id,
        product_id=second_product.id,
    ).one()

    assert first_inventory.quantity_on_hand == Decimal("10.000")
    assert second_inventory.quantity_on_hand == Decimal("1.000")

    assert db_session.query(StockMovement).filter_by(
        reference_type="sale",
        reference_id=sale.id,
    ).count() == 0

    assert db_session.query(AuditLog).filter_by(
        business_id=business.id,
    ).count() == initial_audit_count

    preserved_sale = get_sale(
        db_session,
        business.id,
        sale.id,
    )

    assert preserved_sale.status == "Draft"


def test_sale_cannot_be_completed_twice(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    add_stock(
        db_session,
        business,
        product,
        Decimal("10.000"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    complete_sale(
        db_session,
        business.id,
        sale.id,
        user.id,
    )

    with pytest.raises(SaleAlreadyCompletedError):
        complete_sale(
            db_session,
            business.id,
            sale.id,
            user.id,
        )


def test_record_partial_and_full_payments(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    add_stock(
        db_session,
        business,
        product,
        Decimal("10.000"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    complete_sale(
        db_session,
        business.id,
        sale.id,
        user.id,
    )

    first_payment = record_payment(
        db_session,
        business.id,
        sale.id,
        {
            "amount": Decimal("1000.00"),
            "payment_method": "Cash",
        },
        actor_user_id=user.id,
    )

    assert first_payment.payment_status == "Partially Paid"
    assert len(first_payment.payments) == 1

    second_payment = record_payment(
        db_session,
        business.id,
        sale.id,
        {
            "amount": Decimal("700.00"),
            "payment_method": "M-Pesa",
            "transaction_reference": "MPESA123456",
        },
        actor_user_id=user.id,
    )

    assert second_payment.payment_status == "Paid"
    assert len(second_payment.payments) == 2

    assert second_payment.payments[0].status == "Completed"
    assert second_payment.payments[1].payment_method == "M-Pesa"


def test_record_payment_rejects_overpayment(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    add_stock(
        db_session,
        business,
        product,
        Decimal("10.000"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    complete_sale(
        db_session,
        business.id,
        sale.id,
        user.id,
    )

    with pytest.raises(SaleOverpaymentError):
        record_payment(
            db_session,
            business.id,
            sale.id,
            {
                "amount": Decimal("1800.00"),
                "payment_method": "Cash",
            },
            actor_user_id=user.id,
        )

    assert db_session.query(Payment).filter_by(
        sale_id=sale.id,
    ).count() == 0

    assert get_sale(
        db_session,
        business.id,
        sale.id,
    ).payment_status == "Unpaid"


def test_record_payment_rolls_back_when_audit_logging_fails(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
    monkeypatch,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    add_stock(
        db_session,
        business,
        product,
        Decimal("10.000"),
    )

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    complete_sale(
        db_session,
        business.id,
        sale.id,
        user.id,
    )

    initial_audit_count = db_session.query(AuditLog).filter_by(
        business_id=business.id,
    ).count()

    import app.services.sale as sale_service

    original_create_audit_log = sale_service.create_audit_log

    def failing_create_audit_log(*args, **kwargs):
        kwargs["user_id"] = uuid.uuid4()
        return original_create_audit_log(*args, **kwargs)

    monkeypatch.setattr(
        sale_service,
        "create_audit_log",
        failing_create_audit_log,
    )

    with pytest.raises(IntegrityError):
        record_payment(
            db_session,
            business.id,
            sale.id,
            {
                "amount": Decimal("100.00"),
                "payment_method": "Cash",
            },
            actor_user_id=user.id,
        )

    assert db_session.query(Payment).filter_by(
        business_id=business.id,
        sale_id=sale.id,
    ).count() == 0

    assert db_session.query(AuditLog).filter_by(
        business_id=business.id,
    ).count() == initial_audit_count

    preserved_sale = get_sale(
        db_session,
        business.id,
        sale.id,
    )

    assert preserved_sale.payment_status == "Unpaid"


def test_payment_cannot_be_recorded_for_draft_sale(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    sale = create_sale(
        db_session,
        business.id,
        user.id,
        sale_data(product),
    )

    with pytest.raises(SalePaymentNotAllowedError):
        record_payment(
            db_session,
            business.id,
            sale.id,
            {
                "amount": Decimal("100.00"),
                "payment_method": "Cash",
            },
            actor_user_id=user.id,
        )


def test_create_sale_handles_database_duplicate_sale_number(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
    monkeypatch,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    data = sale_data(product)

    create_sale(
        db_session,
        business.id,
        user.id,
        data,
    )

    # Simulate two requests passing the initial duplicate check.
    monkeypatch.setattr(
        "app.services.sale.sale_repository.get_sale_by_number",
        lambda *args, **kwargs: None,
    )

    with pytest.raises(SaleNumberConflictError):
        create_sale(
            db_session,
            business.id,
            user.id,
            data,
        )


def test_create_sale_does_not_hide_other_integrity_errors(
    db_session,
    create_business,
    create_user,
    create_product,
    sale_data,
):
    business = create_business()
    user = create_user()
    product = create_product(business)

    data = sale_data(
        product,
        sale_source="INVALID",
    )

    with pytest.raises(IntegrityError):
        create_sale(
            db_session,
            business.id,
            user.id,
            data,
        )
