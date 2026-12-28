import json
import os
import sys
from getpass import getpass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_BASE_URL = os.getenv(
    "STOCKPILOT_API_URL",
    "http://127.0.0.1:8000/api/v1",
).rstrip("/")

BUSINESS_NAME = "Prime Tech Electronics"
CATEGORY_NAME = "Laptops"

PRODUCTS = [
    {
        "name": "HP 250 G10 Core i5 8GB 512GB SSD",
        "sku": "LAP-HP-250G10-I5",
        "cost_price": "55000.00",
        "selling_price": "65000.00",
        "reorder_level": "2",
    },
    {
        "name": "HP ProBook 450 G10 Core i5 16GB 512GB SSD",
        "sku": "LAP-HP-PB450G10",
        "cost_price": "85000.00",
        "selling_price": "98000.00",
        "reorder_level": "2",
    },
    {
        "name": "HP EliteBook 840 G10 Core i7 16GB 512GB SSD",
        "sku": "LAP-HP-EB840G10",
        "cost_price": "115000.00",
        "selling_price": "132000.00",
        "reorder_level": "1",
    },
    {
        "name": "Dell Latitude 3440 Core i5 8GB 512GB SSD",
        "sku": "LAP-DELL-LAT3440",
        "cost_price": "62000.00",
        "selling_price": "73000.00",
        "reorder_level": "2",
    },
    {
        "name": "Dell Latitude 5440 Core i7 16GB 512GB SSD",
        "sku": "LAP-DELL-LAT5440",
        "cost_price": "105000.00",
        "selling_price": "122000.00",
        "reorder_level": "1",
    },
    {
        "name": "Lenovo ThinkPad E14 Gen 5 Core i5 16GB 512GB SSD",
        "sku": "LAP-LEN-E14G5",
        "cost_price": "82000.00",
        "selling_price": "95000.00",
        "reorder_level": "2",
    },
    {
        "name": "Lenovo IdeaPad Slim 3 Ryzen 5 8GB 512GB SSD",
        "sku": "LAP-LEN-IDSLIM3",
        "cost_price": "58000.00",
        "selling_price": "69000.00",
        "reorder_level": "2",
    },
    {
        "name": "ASUS VivoBook 15 Core i5 8GB 512GB SSD",
        "sku": "LAP-ASUS-VB15",
        "cost_price": "60000.00",
        "selling_price": "71000.00",
        "reorder_level": "2",
    },
    {
        "name": "Acer Aspire 5 Core i5 8GB 512GB SSD",
        "sku": "LAP-ACER-A515",
        "cost_price": "57000.00",
        "selling_price": "68000.00",
        "reorder_level": "2",
    },
    {
        "name": "Apple MacBook Air M2 8GB 256GB SSD",
        "sku": "LAP-APPLE-MBA-M2",
        "cost_price": "105000.00",
        "selling_price": "120000.00",
        "reorder_level": "1",
    },
]


class APIError(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"API error {status_code}: {detail}")


def api_request(path, method="GET", token=None, business_id=None, body=None):
    headers = {"Accept": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    if business_id:
        headers["X-Business-ID"] = str(business_id)

    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")

    request = Request(
        f"{API_BASE_URL}{path}",
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(request, timeout=30) as response:
            response_text = response.read().decode("utf-8")
            return json.loads(response_text) if response_text else None

    except HTTPError as exc:
        response_text = exc.read().decode("utf-8")

        try:
            error_data = json.loads(response_text)
            detail = error_data.get("detail", error_data)
        except json.JSONDecodeError:
            detail = response_text or exc.reason

        raise APIError(exc.code, detail) from exc

    except URLError as exc:
        raise RuntimeError(
            f"Could not connect to StockPilot API: {exc.reason}"
        ) from exc


def main():
    print("\nStockPilot - Sample Product Seeder")
    print("----------------------------------")

    email = input("Account email: ").strip()
    password = getpass("Account password: ")

    if not email or not password:
        print("Email and password are required.")
        return 1

    try:
        print("\nLogging in...")

        login = api_request(
            "/auth/login",
            method="POST",
            body={"email": email, "password": password},
        )

        access_token = login["access_token"]

        print("Login successful.")

        print("\nFinding business...")

        businesses = api_request(
            "/businesses",
            token=access_token,
        )

        matching_businesses = [
            business
            for business in businesses
            if business["name"].strip().casefold()
            == BUSINESS_NAME.casefold()
        ]

        if len(matching_businesses) != 1:
            print(f"\nExpected exactly one business named '{BUSINESS_NAME}'.")
            print("Businesses available in this account:")

            for business in businesses:
                print(f" - {business['name']}")

            return 1

        business = matching_businesses[0]
        business_id = business["id"]

        print(f"Selected: {business['name']}")

        print("\nFinding product category...")

        categories = api_request(
            "/categories",
            token=access_token,
            business_id=business_id,
        )

        matching_categories = [
            category
            for category in categories
            if category["name"].strip().casefold()
            == CATEGORY_NAME.casefold()
        ]

        if len(matching_categories) != 1:
            print(f"\nCould not find exactly one category named '{CATEGORY_NAME}'.")
            print("Categories available:")

            for category in categories:
                print(f" - {category['name']}")

            return 1

        category_id = matching_categories[0]["id"]
        print(f"Selected category: {CATEGORY_NAME}")

        print("\nChecking existing product SKUs...")

        existing_products = api_request(
            "/products?include_inactive=true",
            token=access_token,
            business_id=business_id,
        )

        existing_skus = {
            product["sku"].strip().casefold()
            for product in existing_products
        }

        products_to_create = [
            product
            for product in PRODUCTS
            if product["sku"].casefold() not in existing_skus
        ]

        skipped_products = [
            product
            for product in PRODUCTS
            if product["sku"].casefold() in existing_skus
        ]

        print(f"\nProducts in this batch: {len(PRODUCTS)}")
        print(f"Already existing (will skip): {len(skipped_products)}")
        print(f"New products to create: {len(products_to_create)}")

        if not products_to_create:
            print("\nAll products already exist. Nothing to create.")
            return 0

        print("\nProducts that will be created:")

        for product in products_to_create:
            print(
                f" - {product['name']} "
                f"({product['sku']})"
            )

        print("\nPrices are illustrative sample data in KES.")

        confirmation = input(
            "\nType CREATE to confirm product creation: "
        ).strip()

        if confirmation != "CREATE":
            print("Cancelled. No products were created.")
            return 0

        created = []
        failed = []

        print("\nCreating products...")

        for product in products_to_create:
            payload = {
                **product,
                "category_id": category_id,
                "unit_of_measure": "piece",
                "is_active": True,
            }

            try:
                result = api_request(
                    "/products",
                    method="POST",
                    token=access_token,
                    business_id=business_id,
                    body=payload,
                )

                created.append(result)
                print(f"SUCCESS: {product['name']}")

            except APIError as exc:
                failed.append((product["name"], exc))
                print(
                    f"FAILED: {product['name']} "
                    f"- HTTP {exc.status_code}: {exc.detail}"
                )

        print("\n----------------------------------")
        print("Product seeding summary")
        print("----------------------------------")
        print(f"Created: {len(created)}")
        print(f"Skipped (existing): {len(skipped_products)}")
        print(f"Failed: {len(failed)}")

        if failed:
            print("\nReview the errors above before retrying.")

        return 1 if failed else 0

    except APIError as exc:
        print(f"\nStockPilot API error: {exc}")
        return 1

    except RuntimeError as exc:
        print(f"\n{exc}")
        print("Make sure your backend server is running.")
        return 1

    except (KeyError, TypeError, ValueError) as exc:
        print(f"\nUnexpected API response: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
