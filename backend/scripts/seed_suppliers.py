
import json
import getpass
import urllib.error
import urllib.request


BASE_URL = "http://127.0.0.1:8000/api/v1"
BUSINESS_NAME = "Prime Tech Electronics"

SUPPLIERS = [
    {
        "name": "Nairobi Electronics Distributors",
        "email": "sales@nairobi-electronics.example",
        "phone": "+254700100101",
        "address": "Nairobi, Kenya",
    },
    {
        "name": "TechSource Kenya",
        "email": "orders@techsource.example",
        "phone": "+254700100102",
        "address": "Nairobi, Kenya",
    },
    {
        "name": "Digital Supplies East Africa",
        "email": "info@digitalsupplies.example",
        "phone": "+254700100103",
        "address": "Nairobi, Kenya",
    },
]


def api_request(path, method="GET", token=None, business_id=None, data=None):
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


def main():
    print()
    print("StockPilot - Sample Supplier Seeder")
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
    print("Checking existing suppliers...")

    existing_suppliers = api_request(
        "/suppliers",
        token=token,
        business_id=business_id,
    )

    existing_names = {
        supplier["name"].strip().casefold()
        for supplier in existing_suppliers
    }

    new_suppliers = [
        supplier
        for supplier in SUPPLIERS
        if supplier["name"].strip().casefold() not in existing_names
    ]

    skipped = len(SUPPLIERS) - len(new_suppliers)

    print()
    print(f"Suppliers in this batch: {len(SUPPLIERS)}")
    print(f"Already existing (will skip): {skipped}")
    print(f"New suppliers to create: {len(new_suppliers)}")

    if not new_suppliers:
        print()
        print("All sample suppliers already exist.")
        return

    print()
    print("Suppliers to be created:")
    print("-----------------------------------")

    for index, supplier in enumerate(new_suppliers, start=1):
        print(f"{index}. {supplier['name']}")
        print(f"   Email: {supplier['email']}")
        print(f"   Phone: {supplier['phone']}")
        print(f"   Address: {supplier['address']}")

    print("-----------------------------------")
    confirmation = input(
        "Type CREATE to continue: "
    ).strip()

    if confirmation != "CREATE":
        print("Cancelled. No suppliers were created.")
        return

    created = 0
    failed = 0

    print()
    print("Creating suppliers...")

    for supplier in new_suppliers:
        try:
            api_request(
                "/suppliers",
                method="POST",
                token=token,
                business_id=business_id,
                data=supplier,
            )

            created += 1
            print(f"Created: {supplier['name']}")

        except Exception as exc:
            failed += 1
            print(f"Failed: {supplier['name']}")
            print(f"Reason: {exc}")

    print()
    print("-----------------------------------")
    print("Supplier seeding summary")
    print("-----------------------------------")
    print(f"Created: {created}")
    print(f"Skipped (existing): {skipped}")
    print(f"Failed: {failed}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print()
        print(f"ERROR: {exc}")
