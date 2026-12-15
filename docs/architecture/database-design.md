# StockPilot

## Database Design Document
**Project:** StockPilot
**Document:** Database Design
**Version:** 1.0
**Database:** PostgreSQL
**ORM:** SQLAlchemy
**Status:** Initial Database Design

---

## 1. Introduction

### 1.1 Purpose
This document defines the logical database structure for StockPilot.

It describes the core database entities, their attributes, relationships, constraints, indexes and data integrity requirements.

The design will guide the implementation of the PostgreSQL database using SQLAlchemy.

### 1.2 Design Objectives
The database must:

- Support multiple independent businesses.
- Maintain secure separation of business data.
- Support inventory and stock movement tracking.
- Record sales and purchases accurately.
- Maintain reliable financial records.
- Support reporting and analytics.
- Preserve historical transaction information.
- Allow future expansion without major structural changes.

---

## 2. Database Technology

| Component | Technology |
|---|---|
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Backend | FastAPI |
| Data Validation | Pydantic |

PostgreSQL will provide relational data storage, transaction management, indexing, constraints and data integrity.

SQLAlchemy will provide the application-level interface for database operations.

Alembic will manage database schema changes through version-controlled migrations.

---

## 3. Database Architecture

### 3.1 Multi-Tenant Database Model
StockPilot will use a shared PostgreSQL database with a shared schema.

Multiple businesses will store their records in the same database infrastructure.

Business-owned records will contain a `business_id` field to identify the tenant to which they belong.

The backend must verify business membership and authorization before accessing or modifying business data.

PostgreSQL Row-Level Security may provide an additional layer of protection.

### 3.2 Primary Keys
Database entities will use UUID primary keys.

UUIDs provide globally unique identifiers and make it easier to reference records across different businesses and services.

### 3.3 Timestamps
Important records will include:

- `created_at`
- `updated_at`

Timestamps will be stored consistently in UTC. The application will handle display and formatting according to the user's local timezone.

---

## 4. Core Database Entities

### 4.1 Businesses
Stores information about registered businesses.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| name | VARCHAR(150) | Business name |
| business_type | VARCHAR(80) | Business industry |
| email | VARCHAR(255) | Business email |
| phone | VARCHAR(30) | Business phone |
| address | TEXT | Business address |
| country | VARCHAR(80) | Business country |
| currency | VARCHAR(3) | Default currency, KES |
| is_active | BOOLEAN | Business account status |
| created_at | TIMESTAMPTZ | Creation timestamp |
| updated_at | TIMESTAMPTZ | Last update |

### 4.2 Users
Stores platform user accounts.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| full_name | VARCHAR(150) | User's name |
| email | VARCHAR(255) | Unique login email |
| password_hash | TEXT | Secure password hash |
| is_active | BOOLEAN | Account status |
| created_at | TIMESTAMPTZ | Creation timestamp |
| updated_at | TIMESTAMPTZ | Last update |

A user account can belong to more than one business through business memberships.

### 4.3 Business Memberships
Connects users to businesses and defines their roles.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| user_id | UUID | References Users |
| role | VARCHAR(30) | Owner, Manager or Staff |
| is_active | BOOLEAN | Membership status |
| created_at | TIMESTAMPTZ | Creation timestamp |

A user may belong to multiple businesses with different roles. A unique constraint will prevent duplicate memberships for the same user and business.

Platform Administrator permissions will be managed separately from ordinary business memberships.

### 4.4 Categories
Stores product categories.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| name | VARCHAR(100) | Category name |
| description | TEXT | Category description |
| created_at | TIMESTAMPTZ | Creation timestamp |

Category names should be unique within a business where appropriate.

### 4.5 Products
Stores product information.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| category_id | UUID | References Categories |
| name | VARCHAR(150) | Product name |
| sku | VARCHAR(100) | Stock keeping unit |
| description | TEXT | Product description |
| cost_price | NUMERIC(14,2) | Unit purchase cost |
| selling_price | NUMERIC(14,2) | Unit selling price |
| reorder_level | NUMERIC(14,3) | Low-stock threshold |
| unit_of_measure | VARCHAR(30) | Unit of measurement |
| is_active | BOOLEAN | Product status |
| created_at | TIMESTAMPTZ | Creation timestamp |
| updated_at | TIMESTAMPTZ | Last update |

SKU values must be unique within each business.

Product names and prices will also be stored as snapshots in completed sales to preserve historical transaction information.

### 4.6 Inventory
Stores the current stock quantity for each product.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| product_id | UUID | References Products |
| quantity_on_hand | NUMERIC(14,3) | Available stock |
| updated_at | TIMESTAMPTZ | Last update |

Each product will have one inventory record per business in the initial single-location MVP. A unique constraint will prevent multiple inventory records for the same product and business.

Negative inventory will be prevented by default.

### 4.7 Stock Movements
Records every stock increase or decrease.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| product_id | UUID | References Products |
| movement_type | VARCHAR(30) | IN, OUT or ADJUSTMENT |
| quantity | NUMERIC(14,3) | Movement quantity |
| reference_type | VARCHAR(30) | Sale, Purchase or Manual |
| reference_id | UUID | Related transaction |
| notes | TEXT | Additional details |
| created_by | UUID | References Users |
| created_at | TIMESTAMPTZ | Movement timestamp |

Stock movements provide a historical record of inventory changes.

Existing movement records should not be silently edited or deleted. Corrections should be recorded through new adjustment movements.

---

## 5. Sales and Payments

### 5.1 Sales
Stores completed and pending sales transactions.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| customer_id | UUID | References Customers, nullable |
| sale_number | VARCHAR(50) | Business-specific sale reference |
| subtotal | NUMERIC(14,2) | Amount before discounts and tax |
| discount_amount | NUMERIC(14,2) | Total discount |
| tax_amount | NUMERIC(14,2) | Applicable tax |
| total_amount | NUMERIC(14,2) | Final sale amount |
| status | VARCHAR(30) | Draft, Completed, Cancelled or Refunded |
| payment_status | VARCHAR(30) | Unpaid, Partially Paid or Paid |
| sale_date | TIMESTAMPTZ | Transaction date |
| created_by | UUID | References Users |
| created_at | TIMESTAMPTZ | Creation timestamp |

Sale numbers must be unique within each business.
Field	Data Type	Description
sale_source	VARCHAR(20)	POS or MANUAL
Why? Our API already accepts sale_source, but the database currently has nowhere to store it. We want to distinguish POS sales from manually recorded sales in reports.

B. Support weighted average stock valuation

In section 4.6 Inventory, add:
Field	Data Type	Description
average_cost	NUMERIC(14,2)	Current weighted average unit cost
Why? Our database document specifies weighted average cost valuation. We need to store the current average cost to support that calculation.

C. Support partially received purchases

In section 6.2 Purchases, change the status description to:

Draft, Partially Received, Received or Cancelled

Then in 6.3 Purchase Items, add:
Field	Data Type	Description
received_quantity	NUMERIC(14,3)	Quantity received so far


### 5.2 Sale Items
Stores the individual products included in each sale.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| sale_id | UUID | References Sales |
| product_id | UUID | References Products |
| product_name | VARCHAR(150) | Product name snapshot |
| sku | VARCHAR(100) | SKU snapshot |
| quantity | NUMERIC(14,3) | Quantity sold |
| unit_price | NUMERIC(14,2) | Selling price snapshot |
| unit_cost | NUMERIC(14,2) | Cost snapshot |
| discount_amount | NUMERIC(14,2) | Item discount |
| tax_amount | NUMERIC(14,2) | Item tax |
| line_total | NUMERIC(14,2) | Final item amount |

Snapshots preserve the original product description and financial values even if the product is later updated. The cost snapshot will support historical gross profit calculations.

### 5.3 Payments
Stores payments associated with sales.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| sale_id | UUID | References Sales |
| amount | NUMERIC(14,2) | Amount received |
| payment_method | VARCHAR(30) | Cash, M-Pesa, Card or Bank |
| transaction_reference | VARCHAR(100) | External payment reference |
| payment_date | TIMESTAMPTZ | Payment timestamp |
| status | VARCHAR(30) | Pending, Completed or Failed |
| created_at | TIMESTAMPTZ | Creation timestamp |

A sale may have multiple payments. This supports partial payments and different payment methods.

The payment records will be the source of truth for amounts received.

---

## 6. Purchases and Suppliers

### 6.1 Suppliers
Stores supplier information.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| name | VARCHAR(150) | Supplier name |
| email | VARCHAR(255) | Supplier email |
| phone | VARCHAR(30) | Supplier phone |
| address | TEXT | Supplier address |
| created_at | TIMESTAMPTZ | Creation timestamp |

### 6.2 Purchases
Stores stock purchase transactions.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| supplier_id | UUID | References Suppliers |
| purchase_number | VARCHAR(50) | Purchase reference |
| subtotal | NUMERIC(14,2) | Purchase subtotal |
| tax_amount | NUMERIC(14,2) | Applicable tax |
| total_amount | NUMERIC(14,2) | Total purchase cost |
| status | VARCHAR(30) | Draft, Received or Cancelled |
| purchase_date | TIMESTAMPTZ | Purchase date |
| created_by | UUID | References Users |
| created_at | TIMESTAMPTZ | Creation timestamp |

### 6.3 Purchase Items
Stores products included in a purchase.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| purchase_id | UUID | References Purchases |
| product_id | UUID | References Products |
| quantity | NUMERIC(14,3) | Quantity purchased |
| unit_cost | NUMERIC(14,2) | Purchase cost |
| line_total | NUMERIC(14,2) | Total item cost |

Receiving a purchase will increase inventory and generate corresponding stock movement records.

---

## 7. Customers and Expenses

### 7.1 Customers
Stores customer information.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| name | VARCHAR(150) | Customer name |
| email | VARCHAR(255) | Customer email |
| phone | VARCHAR(30) | Customer phone |
| address | TEXT | Customer address |
| created_at | TIMESTAMPTZ | Creation timestamp |

Customer records will be optional for ordinary walk-in sales.

### 7.2 Expenses
Stores business expenses.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | References Businesses |
| category | VARCHAR(100) | Expense category |
| description | TEXT | Expense details |
| amount | NUMERIC(14,2) | Expense amount |
| expense_date | DATE | Expense date |
| payment_method | VARCHAR(30) | Payment method |
| created_by | UUID | References Users |
| created_at | TIMESTAMPTZ | Creation timestamp |

Expenses will support business reporting and profit estimates.

---

## 8. Audit Logs
Stores important system activities.

| Field | Data Type | Description |
|---|---|---|
| id | UUID | Primary key |
| business_id | UUID | Associated business, nullable for platform events |
| user_id | UUID | User responsible |
| action | VARCHAR(100) | Action performed |
| entity_type | VARCHAR(80) | Affected entity |
| entity_id | UUID | Affected record |
| details | JSONB | Relevant activity information |
| ip_address | INET | Request IP address, where appropriate |
| created_at | TIMESTAMPTZ | Activity timestamp |

Audit logs will help investigate important changes and support accountability.

Sensitive information such as passwords, authentication tokens and payment credentials must never be recorded in audit logs.

---

## 9. Entity Relationships
The main relationships are:

| Relationship | Cardinality |
|---|---|
| Business → Memberships | One-to-Many |
| User → Memberships | One-to-Many |
| Business → Products | One-to-Many |
| Business → Categories | One-to-Many |
| Category → Products | One-to-Many |
| Product → Inventory | One-to-One in MVP |
| Product → Stock Movements | One-to-Many |
| Business → Sales | One-to-Many |
| Sale → Sale Items | One-to-Many |
| Sale → Payments | One-to-Many |
| Customer → Sales | One-to-Many |
| Supplier → Purchases | One-to-Many |
| Purchase → Purchase Items | One-to-Many |
| Product → Sale Items | One-to-Many |
| Product → Purchase Items | One-to-Many |
| Business → Expenses | One-to-Many |

A user can belong to multiple businesses through the Business Memberships table.

---

## 10. Financial Data Rules

### 10.1 Decimal Precision
Financial values will use PostgreSQL NUMERIC columns rather than floating-point data types. This prevents common floating-point precision errors in monetary calculations.

### 10.2 Currency
The default business currency will be KES. The currency will be configurable at the business level.

A transaction must retain the currency in which it was recorded if multi-currency support is introduced.

### 10.3 Revenue
Sales revenue will be calculated from completed sales, using the agreed treatment of discounts, taxes, refunds and cancellations.

Payments received must be reported separately from sales revenue.

### 10.4 Gross Profit
Gross profit will be calculated using:

> Gross Profit = Net Sales Revenue - Cost of Goods Sold

The cost snapshot stored in sale items will support historical gross profit reporting.

### 10.5 Expenses and Net Profit
An initial net profit estimate will use:

> Net Profit Estimate = Gross Profit - Recorded Operating Expenses

This is a management reporting estimate, not a substitute for formal accounting or tax reporting.

### 10.6 Stock Valuation
The initial inventory valuation method will be weighted average cost. The system will maintain a cost basis for inventory as purchases are received.

Historical sale item cost snapshots will preserve the cost used when each sale was completed.

---

## 11. Data Integrity and Constraints
The database will enforce the following rules:

1. Every business-owned record must be associated with a valid business.
2. A user must have an active membership before accessing a business.
3. Product SKUs must be unique within a business.
4. Sale numbers must be unique within a business.
5. Purchase numbers must be unique within a business.
6. Inventory quantities must not be negative by default.
7. Financial calculations must use decimal precision.
8. Sale items must belong to their associated sale and business.
9. Purchase items must belong to their associated purchase and business.
10. Stock movements must be recorded for inventory changes.
11. Completed transactions must preserve historical financial snapshots.
12. Important records must maintain creation and update timestamps.

Where appropriate, composite foreign keys and unique constraints will be used to prevent relationships between records belonging to different businesses.

---

## 12. Indexing Strategy
Indexes will improve database query performance.

Initial indexes will include:

- `business_id` on business-owned tables.
- `user_id` on memberships.
- `business_id` and `sku` on products.
- `business_id` and `sale_date` on sales.
- `business_id` and `purchase_date` on purchases.
- `product_id` on stock movements.
- `customer_id` on sales.
- `supplier_id` on purchases.
- `created_at` on audit logs.

Composite indexes will be introduced where query patterns justify them. Unique constraints will also create indexes where supported by PostgreSQL.

---

## 13. Data Retention and Deletion
Important transactional records should not be permanently deleted during ordinary business operations.

Products, customers and suppliers may be deactivated or archived.

Completed sales, payments, purchases, stock movements and audit records should be retained for historical reporting and accountability.

Where a transaction must be reversed, the system should create an appropriate reversal or adjustment record rather than silently removing its history.

Retention periods and deletion procedures will be defined before production deployment in accordance with applicable legal requirements.

---

## 14. Future Database Enhancements
The database may be extended to support:

- Multiple business branches.
- Multiple warehouses.
- Warehouse-specific inventory.
- Barcode management.
- Purchase orders.
- Supplier payments.
- Customer credit accounts.
- M-Pesa transaction integration.
- Advanced financial reporting.
- Machine learning and forecasting datasets.

The initial design will avoid introducing unnecessary complexity before these features are required.

---

## 15. Document Status
This document establishes the initial logical database design for StockPilot.

The physical database implementation will be developed using SQLAlchemy models and Alembic migrations.

All database changes must preserve data integrity, business isolation and transaction consistency.

**End of Document.**
