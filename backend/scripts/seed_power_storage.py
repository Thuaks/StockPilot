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
CATEGORY_NAME = "Power & Storage"

PRODUCTS = [
    {
        "name": "Oraimo PowerBox 10000mAh Power Bank",
        "sku": "PWR-ORA-10K",
        "cost_price": "1800.00",
        "selling_price": "2600.00",
        "reorder_level": "5",
    },
    {
        "name": "Anker 20000mAh Power Bank",
        "sku": "PWR-ANK-20K",
        "cost_price": "4500.00",
        "selling_price": "6000.00",
        "reorder_level": "3",
    },
    {
        "name": "Samsung 10000mAh Power Bank",
        "sku": "PWR-SAM-10K",
        "cost_price": "2500.00",
        "selling_price": "3500.00",
        "reorder_level": "3",
    },
    {
        "name": "SanDisk Ultra 64GB USB Flash Drive",
        "sku": "PWR-SD-USB64",
        "cost_price": "600.00",
        "selling_price": "1000.00",
        "reorder_level": "8",
    },
    {
        "name": "SanDisk Ultra 128GB USB Flash Drive",
        "sku": "PWR-SD-USB128",
        "cost_price": "1000.00",
        "selling_price": "1500.00",
        "reorder_level": "5",
    },
    {
        "name": "Kingston DataTraveler 256GB USB Flash Drive",
        "sku": "PWR-KNG-USB256",
        "cost_price": "1800.00",
        "selling_price": "2500.00",
        "reorder_level": "3",
    },
    {
        "name": "SanDisk Ultra 128GB MicroSD Card",
        "sku": "PWR-SD-MSD128",
        "cost_price": "1200.00",
        "selling_price": "1800.00",
        "reorder_level": "5",
    },
    {
        "name": "Samsung EVO Plus 256GB MicroSD Card",
        "sku": "PWR-SAM-MSD256",
        "cost_price": "2200.00",
        "selling_price": "3000.00",
        "reorder_level": "3",
    },
    {
        "name": "Seagate 1TB External Portable Hard Drive",
        "sku": "PWR-SEA-HDD1T",
        "cost_price": "6500.00",
        "selling_price": "8000.00",
        "reorder_level": "2",
    },
    {
        "name": "Kingston 500GB External SSD",
        "sku": "PWR-KNG-SSD500",
        "cost_price": "6500.00",
        "selling_price": "8200.00",
        "reorder_level": "2",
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
