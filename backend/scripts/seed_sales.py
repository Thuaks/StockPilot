import getpass
import json
import urllib.error
import urllib.request
from decimal import Decimal, ROUND_HALF_UP


BASE_URL = "http://127.0.0.1:8000/api/v1"
BUSINESS_NAME = "Prime Tech Electronics"

SALE_NUMBER_PREFIX = "DEMO-SALE-2026"
PAYMENT_REFERENCE_PREFIX = "DEMO-SALE-PAY-2026"

SALES_COUNT = 12
PRODUCTS_PER_SALE = 2
QUANTITY_PER_PRODUCT = Decimal("1.000")

PAYMENT_METHODS = [
    "Cash",
    "M-Pesa",
    "Card",
    "Bank",
]

PARTIAL_PAYMENT_COUNT = 4


def api_request(
    path,
    method="GET",
    token=None,
    business_id=None,
    data=None,
):
    url = f"{BASE_URL}{path}"

    headers = {
        "Accept": "application/json",
    }

    if data is not None:
        headers["Content-Type"] = "application/json"

    if token:
        headers["Authorization"] = f"Bearer {token}"

    if business_id:
        headers["X-Business-ID"] = str(business_id)

    body = None

    if data is not None:
        body = json.dumps(data).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response_body = response.read()

            if not response_body:
                return None

            return json.loads(response_body.decode("utf-8"))

    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"API request failed ({exc.code}): {error_body}"
        ) from exc

    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not connect to StockPilot API: {exc.reason}"
        ) from exc


def get_all_sales(token, business_id):
    sales = []
    page = 1

    while True:
        result = api_request(
            f"/sales?page={page}&page_size=100",
            token=token,
            business_id=business_id,
        )

        sales.extend(result["items"])

        if page >= result["pages"]:
            break

        page += 1

    return sales


def get_sale(
    sale_id,
    token,
    business_id,
):
    return api_request(
        f"/sales/{sale_id}",
        token=token,
        business_id=business_id,
    )


def money(value):
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def build_sales(products):
    required_products = SALES_COUNT * PRODUCTS_PER_SALE

    if len(products) < required_products:
        raise RuntimeError(
            f"At least {required_products} active products are required. "
            f"Found: {len(products)}."
        )

    sales = []

    for index in range(SALES_COUNT):
        sale_number = index + 1

        selected_products = products[
            index * PRODUCTS_PER_SALE:
            (index + 1) * PRODUCTS_PER_SALE
        ]

        items = []

        for product in selected_products:
            items.append({
                "product_id": product["id"],
                "quantity": f"{QUANTITY_PER_PRODUCT:.3f}",
                "discount_amount": "0.00",
                "tax_amount": "0.00",
            })

        sales.append({
            "sale_number": (
                f"{SALE_NUMBER_PREFIX}-{sale_number:03d}"
            ),
            "sale_source": (
                "POS" if index % 2 == 0 else "MANUAL"
            ),
            "payment_method": PAYMENT_METHODS[
                index % len(PAYMENT_METHODS)
            ],
            "payment_reference": (
                f"{PAYMENT_REFERENCE_PREFIX}-{sale_number:03d}"
            ),
            "payment_type": (
                "partial"
                if index >= SALES_COUNT - PARTIAL_PAYMENT_COUNT
                else "full"
            ),
            "items": items,
        })

    return sales


def validate_existing_sale(sale, batch):
    if sale["sale_source"] != batch["sale_source"]:
        raise RuntimeError(
            f"{batch['sale_number']} already exists with a different "
            "sale source. No automatic changes made."
        )

    expected_items = {
        item["product_id"]: Decimal(item["quantity"])
        for item in batch["items"]
    }

    actual_items = {
        item["product_id"]: Decimal(str(item["quantity"]))
        for item in sale["items"]
    }

    if expected_items != actual_items:
        raise RuntimeError(
            f"{batch['sale_number']} already exists, but its products "
            "or quantities differ from this seed batch. "
            "No automatic changes made."
        )


def check_stock(batch, inventory_by_product):
    for item in batch["items"]:
        product_id = item["product_id"]
        required = Decimal(item["quantity"])

        inventory = inventory_by_product.get(product_id)

        if inventory is None:
            raise RuntimeError(
                f"No inventory record exists for product {product_id}."
            )

        available = Decimal(
            str(inventory["quantity_on_hand"])
        )

        if available < required:
            raise RuntimeError(
                f"Insufficient stock for product {product_id}. "
                f"Available: {available}, required: {required}."
            )


def complete_sale(
    sale,
    batch,
    token,
    business_id,
    inventory_by_product,
):
    if sale["status"] == "Completed":
        return False

    if sale["status"] != "Draft":
        raise RuntimeError(
            f"Sale is in '{sale['status']}' status and cannot "
            "be completed automatically."
        )

    check_stock(batch, inventory_by_product)

    api_request(
        f"/sales/{sale['id']}/complete",
        method="POST",
        token=token,
        business_id=business_id,
    )

    for item in batch["items"]:
        product_id = item["product_id"]

        inventory_by_product[product_id]["quantity_on_hand"] = (
            Decimal(
                str(
                    inventory_by_product[product_id][
                        "quantity_on_hand"
                    ]
                )
            )
            - Decimal(item["quantity"])
        )

    return True


def record_expected_payment(
    sale,
    batch,
    token,
    business_id,
):
    if sale["status"] != "Completed":
        raise RuntimeError(
            "Payment cannot be recorded because the sale "
            "is not completed."
        )

    existing_payments = sale.get("payments", [])

    reference = batch["payment_reference"]

    if any(
        payment.get("transaction_reference") == reference
        for payment in existing_payments
    ):
        return "already recorded"

    completed_amount = sum(
        (
            Decimal(str(payment["amount"]))
            for payment in existing_payments
            if payment.get("status") == "Completed"
        ),
        Decimal("0.00"),
    )

    total_amount = Decimal(str(sale["total_amount"]))

    if batch["payment_type"] == "full":
        target_amount = total_amount
    else:
        target_amount = money(total_amount / Decimal("2"))

    amount_to_record = money(target_amount - completed_amount)

    if amount_to_record <= Decimal("0.00"):
        return "already covered"

    if completed_amount + amount_to_record > total_amount:
        raise RuntimeError(
            "The expected payment would exceed the sale total."
        )

    api_request(
        f"/sales/{sale['id']}/payments",
        method="POST",
        token=token,
        business_id=business_id,
        data={
            "amount": f"{amount_to_record:.2f}",
            "payment_method": batch["payment_method"],
            "transaction_reference": reference,
        },
    )

    return f"KES {amount_to_record:,.2f}"


def main():
    print()
    print("StockPilot - Sample Sales Seeder")
    print("--------------------------------")

    email = input("Account email: ").strip()
    password = getpass.getpass("Account password: ")

    print()
    print("Logging in...")

    login = api_request(
        "/auth/login",
        method="POST",
        data={
            "email": email,
            "password": password,
        },
    )

    token = login["access_token"]

    print("Login successful.")
    print()
    print("Finding business...")

    businesses = api_request(
        "/businesses",
        token=token,
    )

    business = next(
        (
            item
            for item in businesses
            if item["name"] == BUSINESS_NAME
        ),
        None,
    )

    if business is None:
        raise RuntimeError(
            f"Business '{BUSINESS_NAME}' was not found."
        )

    business_id = business["id"]

    print(f"Selected: {business['name']}")
    print()
    print("Loading active products...")

    products = api_request(
        "/products",
        token=token,
        business_id=business_id,
    )

    active_products = sorted(
        [
            product
            for product in products
            if product["is_active"]
        ],
        key=lambda product: product["sku"],
    )

    print(f"Active products found: {len(active_products)}")

    batches = build_sales(active_products)

    print()
    print("Loading inventory...")

    inventory = api_request(
        "/inventory",
        token=token,
        business_id=business_id,
    )

    inventory_by_product = {
        item["product_id"]: item
        for item in inventory
    }

    print(f"Inventory records found: {len(inventory)}")
    print()
    print("Checking existing sales...")

    existing_sales = get_all_sales(
        token,
        business_id,
    )

    sales_by_number = {
        sale["sale_number"]: sale
        for sale in existing_sales
    }

    new_count = 0
    existing_count = 0

    for batch in batches:
        existing = sales_by_number.get(
            batch["sale_number"]
        )

        if existing is None:
            new_count += 1
        else:
            validate_existing_sale(existing, batch)
            existing_count += 1

    full_count = SALES_COUNT - PARTIAL_PAYMENT_COUNT

    print()
    print("--------------------------------")
    print("Sales seeding plan")
    print("--------------------------------")
    print(f"Active products: {len(active_products)}")
    print(f"Sales in this batch: {len(batches)}")
    print(f"New sales: {new_count}")
    print(f"Existing matching sales: {existing_count}")
    print(f"Products per sale: {PRODUCTS_PER_SALE}")
    print(f"Quantity per product: {QUANTITY_PER_PRODUCT:.3f}")
    print(f"Fully paid sales: {full_count}")
    print(f"Partially paid sales: {PARTIAL_PAYMENT_COUNT}")
    print("--------------------------------")
    print()

    for batch in batches:
        print(
            f"{batch['sale_number']} | "
            f"{batch['sale_source']} | "
            f"{batch['payment_method']} | "
            f"{batch['payment_type']} payment"
        )

    print()
    print(
        "Completing these sales will deduct stock from inventory. "
        "The script checks stock before completing each sale."
    )
    print()

    confirmation = input(
        "Type CREATE to continue: "
    ).strip()

    if confirmation != "CREATE":
        print("Cancelled. No sales or payments were created.")
        return

    created = 0
    completed = 0
    already_completed = 0
    payments_recorded = 0
    payments_existing = 0
    failed = 0

    print()
    print("Processing sales...")

    for batch in batches:
        sale_number = batch["sale_number"]

        try:
            sale = sales_by_number.get(sale_number)

            if sale is None:
                sale = api_request(
                    "/sales",
                    method="POST",
                    token=token,
                    business_id=business_id,
                    data={
                        "sale_number": sale_number,
                        "sale_source": batch["sale_source"],
                        "discount_amount": "0.00",
                        "tax_amount": "0.00",
                        "items": batch["items"],
                    },
                )

                created += 1
                print(f"Created: {sale_number}")

            if complete_sale(
                sale,
                batch,
                token,
                business_id,
                inventory_by_product,
            ):
                completed += 1
                print(f"Completed: {sale_number}")
            else:
                already_completed += 1
                print(f"Already completed: {sale_number}")

            sale = get_sale(
                sale["id"],
                token,
                business_id,
            )

            payment_result = record_expected_payment(
                sale,
                batch,
                token,
                business_id,
            )

            if payment_result in (
                "already recorded",
                "already covered",
            ):
                payments_existing += 1
                print(
                    f"Payment already handled: {sale_number} "
                    f"({payment_result})"
                )
            else:
                payments_recorded += 1
                print(
                    f"Payment recorded: {sale_number} "
                    f"({payment_result})"
                )

        except Exception as exc:
            failed += 1
            print(f"Failed: {sale_number}")
            print(f"Reason: {exc}")

    print()
    print("--------------------------------")
    print("Sales seeding summary")
    print("--------------------------------")
    print(f"Created: {created}")
    print(f"Completed: {completed}")
    print(f"Already completed: {already_completed}")
    print(f"Payments recorded: {payments_recorded}")
    print(f"Payments already handled: {payments_existing}")
    print(f"Failed: {failed}")
    print("--------------------------------")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print()
        print(f"ERROR: {exc}")
