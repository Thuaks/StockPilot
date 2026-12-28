
import getpass
import json
import urllib.error
import urllib.request
from datetime import date, timedelta
from decimal import Decimal


BASE_URL = "http://127.0.0.1:8000/api/v1"
BUSINESS_NAME = "Prime Tech Electronics"

EXPENSE_PREFIX = "DEMO EXPENSE 2026"

EXPENSE_BATCH = [
    {
        "category": "Rent",
        "description": "Monthly shop rent",
        "amount": Decimal("15000.00"),
        "days_ago": 25,
        "payment_method": "Bank",
    },
    {
        "category": "Transport",
        "description": "Product collection and delivery transport",
        "amount": Decimal("1800.00"),
        "days_ago": 21,
        "payment_method": "M-Pesa",
    },
    {
        "category": "Utilities",
        "description": "Shop electricity and water bills",
        "amount": Decimal("4500.00"),
        "days_ago": 17,
        "payment_method": "Cash",
    },
    {
        "category": "Marketing",
        "description": "Social media advertising",
        "amount": Decimal("6000.00"),
        "days_ago": 14,
        "payment_method": "Card",
    },
    {
        "category": "Internet",
        "description": "Monthly business internet subscription",
        "amount": Decimal("2500.00"),
        "days_ago": 10,
        "payment_method": "M-Pesa",
    },
    {
        "category": "Packaging",
        "description": "Shopping bags and product packaging",
        "amount": Decimal("3200.00"),
        "days_ago": 7,
        "payment_method": "Cash",
    },
    {
        "category": "Cleaning",
        "description": "Shop cleaning supplies",
        "amount": Decimal("1500.00"),
        "days_ago": 3,
        "payment_method": "Cash",
    },
    {
        "category": "Repairs",
        "description": "Shop equipment maintenance",
        "amount": Decimal("3800.00"),
        "days_ago": 0,
        "payment_method": "M-Pesa",
    },
]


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


def get_all_expenses(token, business_id):
    expenses = []
    page = 1

    while True:
        result = api_request(
            f"/expenses?page={page}&page_size=100",
            token=token,
            business_id=business_id,
        )

        expenses.extend(result["items"])

        if page >= result["pages"]:
            break

        page += 1

    return expenses


def build_expenses():
    today = date.today()
    expenses = []

    for index, item in enumerate(EXPENSE_BATCH, start=1):
        expense_date = today - timedelta(
            days=item["days_ago"]
        )

        expenses.append({
            "description": (
                f"{EXPENSE_PREFIX}-{index:03d} | "
                f"{item['description']}"
            ),
            "category": item["category"],
            "amount": item["amount"],
            "expense_date": expense_date.isoformat(),
            "payment_method": item["payment_method"],
        })

    return expenses


def validate_existing_expense(existing, expected):
    if existing["category"] != expected["category"]:
        raise RuntimeError(
            f"An expense with description "
            f"'{expected['description']}' already exists, "
            "but its category differs. No automatic changes made."
        )

    if Decimal(str(existing["amount"])) != expected["amount"]:
        raise RuntimeError(
            f"An expense with description "
            f"'{expected['description']}' already exists, "
            "but its amount differs. No automatic changes made."
        )

    if existing["payment_method"] != expected["payment_method"]:
        raise RuntimeError(
            f"An expense with description "
            f"'{expected['description']}' already exists, "
            "but its payment method differs. No automatic changes made."
        )


def main():
    print()
    print("StockPilot - Sample Expenses Seeder")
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
    print("Building expense batch...")

    batches = build_expenses()

    print("Loading existing expenses...")

    existing_expenses = get_all_expenses(
        token,
        business_id,
    )

    expenses_by_description = {
        expense["description"]: expense
        for expense in existing_expenses
    }

    new_count = 0
    existing_count = 0

    for batch in batches:
        existing = expenses_by_description.get(
            batch["description"]
        )

        if existing is None:
            new_count += 1
        else:
            validate_existing_expense(existing, batch)
            existing_count += 1

    total_amount = sum(
        (item["amount"] for item in batches),
        Decimal("0.00"),
    )

    print()
    print("-----------------------------------")
    print("Expense seeding plan")
    print("-----------------------------------")
    print(f"Expenses in this batch: {len(batches)}")
    print(f"New expenses: {new_count}")
    print(f"Existing matching expenses: {existing_count}")
    print(f"Total planned amount: KES {total_amount:,.2f}")
    print("-----------------------------------")
    print()

    for batch in batches:
        status = (
            "EXISTS"
            if batch["description"] in expenses_by_description
            else "NEW"
        )

        print(
            f"{status} | "
            f"{batch['expense_date']} | "
            f"{batch['category']} | "
            f"KES {batch['amount']:,.2f} | "
            f"{batch['payment_method']}"
        )

        print(f"  {batch['description']}")

    print()
    print(
        "This script creates expenses through the StockPilot API. "
        "Existing matching expenses will be skipped."
    )
    print()

    confirmation = input(
        "Type CREATE to continue: "
    ).strip()

    if confirmation != "CREATE":
        print("Cancelled. No expenses were created.")
        return

    created = 0
    already_existing = 0
    failed = 0

    print()
    print("Processing expenses...")

    for batch in batches:
        description = batch["description"]

        try:
            existing = expenses_by_description.get(description)

            if existing is not None:
                already_existing += 1
                print(f"Already exists: {description}")
                continue

            result = api_request(
                "/expenses",
                method="POST",
                token=token,
                business_id=business_id,
                data={
                    "category": batch["category"],
                    "description": description,
                    "amount": f"{batch['amount']:.2f}",
                    "expense_date": batch["expense_date"],
                    "payment_method": batch["payment_method"],
                },
            )

            created += 1

            print(
                f"Created: {description} | "
                f"KES {Decimal(str(result['amount'])):,.2f}"
            )

        except Exception as exc:
            failed += 1
            print(f"Failed: {description}")
            print(f"Reason: {exc}")

    print()
    print("-----------------------------------")
    print("Expenses seeding summary")
    print("-----------------------------------")
    print(f"Created: {created}")
    print(f"Already existing: {already_existing}")
    print(f"Failed: {failed}")
    print("-----------------------------------")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print()
        print(f"ERROR: {exc}")
