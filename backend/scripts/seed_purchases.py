import getpass
import json
import urllib.error
import urllib.request
from decimal import Decimal, ROUND_HALF_UP


BASE_URL = "http://127.0.0.1:8000/api/v1"
BUSINESS_NAME = "Prime Tech Electronics"

SUPPLIER_NAMES = [
    "Nairobi Electronics Distributors",
    "TechSource Kenya",
    "Digital Supplies East Africa",
]

PRODUCTS_PER_PURCHASE = 20
QUANTITY_PER_PRODUCT = Decimal("3.000")

PURCHASE_NUMBER_PREFIX = "DEMO-PO-2026"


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


def get_all_purchases(token, business_id):
    purchases = []
    page = 1

    while True:
        result = api_request(
            f"/purchases?page={page}&page_size=100",
            token=token,
            business_id=business_id,
        )

        purchases.extend(result["items"])

        if page >= result["pages"]:
            break

        page += 1

    return purchases


def money(value):
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def build_purchase_batches(products, suppliers):
    batches = []

    for start in range(0, len(products), PRODUCTS_PER_PURCHASE):
        batch_number = len(batches) + 1
        batch_products = products[
            start:start + PRODUCTS_PER_PURCHASE
        ]

        supplier = suppliers[
            (batch_number - 1) % len(suppliers)
        ]

        purchase_number = (
            f"{PURCHASE_NUMBER_PREFIX}-{batch_number:03d}"
        )

        items = []

        for product in batch_products:
            items.append({
                "product_id": product["id"],
                "quantity": f"{QUANTITY_PER_PRODUCT:.3f}",
                "unit_cost": f"{money(product['cost_price']):.2f}",
            })

        batches.append({
            "purchase_number": purchase_number,
            "supplier_id": supplier["id"],
            "supplier_name": supplier["name"],
            "items": items,
        })

    return batches


def validate_existing_purchase(purchase, batch):
    if purchase["supplier_id"] != batch["supplier_id"]:
        raise RuntimeError(
            f"{batch['purchase_number']} already exists with "
            "a different supplier. No automatic changes made."
        )

    expected_items = {
        item["product_id"]: (
            Decimal(item["quantity"]),
            Decimal(item["unit_cost"]),
        )
        for item in batch["items"]
    }

    actual_items = {
        item["product_id"]: (
            Decimal(str(item["quantity"])),
            Decimal(str(item["unit_cost"])),
        )
        for item in purchase["items"]
    }

    if expected_items != actual_items:
        raise RuntimeError(
            f"{batch['purchase_number']} already exists, but its "
            "items or costs differ from this seed batch. "
            "No automatic changes made."
        )


def receive_outstanding_items(
    purchase,
    token,
    business_id,
):
    outstanding_items = []

    for item in purchase["items"]:
        ordered = Decimal(str(item["quantity"]))
        received = Decimal(str(item["received_quantity"]))
        outstanding = ordered - received

        if outstanding > 0:
            outstanding_items.append({
                "purchase_item_id": item["id"],
                "quantity_received": f"{outstanding:.3f}",
            })

    if not outstanding_items:
        return False

    api_request(
        f"/purchases/{purchase['id']}/receive",
        method="POST",
        token=token,
        business_id=business_id,
        data={
            "items": outstanding_items,
            "notes": "Sample inventory received through StockPilot demo seeder.",
        },
    )

    return True


def main():
    print()
    print("StockPilot - Sample Purchase Seeder")
    print("-----------------------------------")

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
    print("Loading suppliers...")

    existing_suppliers = api_request(
        "/suppliers",
        token=token,
        business_id=business_id,
    )

    suppliers_by_name = {
        supplier["name"]: supplier
        for supplier in existing_suppliers
    }

    missing_suppliers = [
        name
        for name in SUPPLIER_NAMES
        if name not in suppliers_by_name
    ]

    if missing_suppliers:
        raise RuntimeError(
            "Required sample suppliers are missing: "
            + ", ".join(missing_suppliers)
        )

    suppliers = [
        suppliers_by_name[name]
        for name in SUPPLIER_NAMES
    ]

    print("All three sample suppliers found.")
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

    if not active_products:
        raise RuntimeError(
            "No active products were found."
        )

    print(f"Active products found: {len(active_products)}")

    batches = build_purchase_batches(
        active_products,
        suppliers,
    )

    print()
    print("Checking existing purchase orders...")

    existing_purchases = get_all_purchases(
        token,
        business_id,
    )

    purchases_by_number = {
        purchase["purchase_number"]: purchase
        for purchase in existing_purchases
    }

    new_count = 0
    existing_count = 0

    for batch in batches:
        existing = purchases_by_number.get(
            batch["purchase_number"]
        )

        if existing is None:
            new_count += 1
        else:
            validate_existing_purchase(existing, batch)
            existing_count += 1

    print()
    print("-----------------------------------")
    print("Purchase seeding plan")
    print("-----------------------------------")
    print(f"Active products: {len(active_products)}")
    print(f"Purchase orders in this batch: {len(batches)}")
    print(f"New purchase orders: {new_count}")
    print(f"Existing purchase orders: {existing_count}")
    print(f"Quantity per product: {QUANTITY_PER_PRODUCT:.3f}")
    print()

    for batch in batches:
        print(
            f"{batch['purchase_number']} - "
            f"{batch['supplier_name']}"
        )
        print(f"   Products: {len(batch['items'])}")

    print("-----------------------------------")
    print()
    print(
        "Existing matching orders will only receive "
        "quantities that are still outstanding."
    )

    confirmation = input(
        "Type CREATE to continue: "
    ).strip()

    if confirmation != "CREATE":
        print("Cancelled. No purchase orders were created or received.")
        return

    created = 0
    received = 0
    already_complete = 0
    failed = 0

    print()
    print("Processing purchase orders...")

    for batch in batches:
        purchase_number = batch["purchase_number"]

        try:
            purchase = purchases_by_number.get(
                purchase_number
            )

            if purchase is None:
                purchase = api_request(
                    "/purchases",
                    method="POST",
                    token=token,
                    business_id=business_id,
                    data={
                        "supplier_id": batch["supplier_id"],
                        "purchase_number": purchase_number,
                        "tax_amount": "0.00",
                        "items": batch["items"],
                    },
                )

                created += 1
                print(f"Created: {purchase_number}")

            if purchase["status"] == "Cancelled":
                raise RuntimeError(
                    "This purchase order is cancelled. "
                    "It must be reviewed manually."
                )

            if receive_outstanding_items(
                purchase,
                token,
                business_id,
            ):
                received += 1
                print(f"Received outstanding stock: {purchase_number}")
            else:
                already_complete += 1
                print(f"Already fully received: {purchase_number}")

        except Exception as exc:
            failed += 1
            print(f"Failed: {purchase_number}")
            print(f"Reason: {exc}")

    print()
    print("-----------------------------------")
    print("Purchase seeding summary")
    print("-----------------------------------")
    print(f"Created: {created}")
    print(f"Received: {received}")
    print(f"Already complete: {already_complete}")
    print(f"Failed: {failed}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print()
        print(f"ERROR: {exc}")
