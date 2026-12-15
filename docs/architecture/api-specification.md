 # StockPilot

## API Specification Document
**Project:** StockPilot
**Document:** API Specification
**Version:** 1.0
**API Style:** REST
**Backend:** FastAPI
**Data Format:** JSON
**Protocol:** HTTPS
**API Version:** v1
**Status:** Initial API Design

---

## 1. Introduction

### 1.1 Purpose
This document defines the REST API structure for StockPilot.

It specifies the available endpoints, HTTP methods, request formats, response formats, authentication requirements and expected error handling.

The API will allow the React frontend to communicate with the FastAPI backend.

### 1.2 API Objectives
The API must:

- Provide secure access to business data.
- Support multiple independent businesses.
- Enforce authentication and authorization.
- Support inventory and transaction management.
- Provide reliable responses to frontend requests.
- Support reporting and analytics.
- Allow future third-party integrations.

---

## 2. API Architecture
StockPilot will use RESTful API principles.

The frontend will communicate with the backend using HTTP requests and JSON data.

All production API communication will use HTTPS.

### 2.1 Base URL
Development:

`http://localhost:8000/api/v1`

Production:

`https://api.stockpilot.example/api/v1`

The production address is a placeholder and will be replaced during deployment.

### 2.2 API Versioning
All initial endpoints will use the `/api/v1/` prefix.

Future breaking changes may be introduced through a new API version.

### 2.3 Data Format
JSON will be used for request and response bodies.

Example:

```json
{
	"name": "Wireless Mouse",
	"sku": "ELEC-001",
	"cost_price": 650.00,
	"selling_price": 950.00,
	"reorder_level": 5
}
```

---

## 3. Authentication
Authentication will use secure access tokens.

Protected endpoints will require a valid access token.

### 3.1 Authentication Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register a user |
| POST | `/auth/login` | Authenticate a user |
| POST | `/auth/refresh` | Refresh access token |
| POST | `/auth/logout` | End a user session |
| GET | `/auth/me` | Retrieve current user |

### 3.2 Login Request
`POST /auth/login`

Request:

```json
{
	"email": "user@example.com",
	"password": "example-password"
}
```

Example successful response:

```json
{
	"access_token": "example-access-token",
	"token_type": "bearer",
	"expires_in": 1800
}
```

The example token is illustrative only.

Production tokens must be securely generated and validated.

### 3.3 Authorization Header
Protected requests will include:

`Authorization: Bearer <access_token>`

Authentication alone does not grant access to every business or resource.

The backend must verify the user's membership and permissions.

---

## 4. Business Management Endpoints
These endpoints manage business accounts and configuration.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/businesses` | Create a business |
| GET | `/businesses` | List accessible businesses |
| GET | `/businesses/{business_id}` | Retrieve business details |
| PATCH | `/businesses/{business_id}` | Update business details |
| GET | `/businesses/{business_id}/members` | List business members |
| POST | `/businesses/{business_id}/members` | Invite or add a member |
| PATCH | `/businesses/{business_id}/members/{member_id}` | Update membership |
| DELETE | `/businesses/{business_id}/members/{member_id}` | Deactivate membership |

Business membership and owner permissions must be verified for every protected operation.

---

## 5. Product Management Endpoints
These endpoints manage the product catalogue.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/products` | Create a product |
| GET | `/products` | List products |
| GET | `/products/{product_id}` | Retrieve product details |
| PATCH | `/products/{product_id}` | Update a product |
| DELETE | `/products/{product_id}` | Deactivate a product |
| GET | `/categories` | List categories |
| POST | `/categories` | Create a category |
| PATCH | `/categories/{category_id}` | Update a category |
| DELETE | `/categories/{category_id}` | Deactivate a category |

### 5.1 Product Creation Request
`POST /products`

Example:

```json
{
	"name": "Wireless Mouse",
	"sku": "ELEC-001",
	"description": "Wireless optical mouse",
	"category_id": "00000000-0000-0000-0000-000000000001",
	"cost_price": 650.00,
	"selling_price": 950.00,
	"reorder_level": 5,
	"unit_of_measure": "piece"
}
```

The backend will validate the product information and ensure SKU uniqueness within the business.

The business identifier must be obtained from the authenticated business context or verified against the user's authorized membership. It must not be trusted simply because the client submits it.

---

## 6. Inventory Management Endpoints
These endpoints manage stock levels and inventory movements.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/inventory` | Retrieve inventory |
| GET | `/inventory/{product_id}` | Retrieve product stock |
| POST | `/inventory/adjustments` | Record a stock adjustment |
| GET | `/inventory/movements` | Retrieve stock movement history |
| GET | `/inventory/low-stock` | Retrieve low-stock products |

### 6.1 Stock Adjustment Request
`POST /inventory/adjustments`

Example:

```json
{
	"product_id": "00000000-0000-0000-0000-000000000002",
	"movement_type": "IN",
	"quantity": 20,
	"notes": "Additional stock received"
}
```

The backend must:

1. Validate the user's permissions.
2. Verify the product belongs to the selected business.
3. Validate the adjustment quantity.
4. Update inventory.
5. Create a stock movement record.
6. Commit both changes in one database transaction.

---

## 7. Sales Management Endpoints
These endpoints support both manual sales and POS transactions.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/sales` | Create a sale |
| GET | `/sales` | List sales |
| GET | `/sales/{sale_id}` | Retrieve sale details |
| POST | `/sales/{sale_id}/payments` | Record a payment |
| POST | `/sales/{sale_id}/cancel` | Cancel a sale |
| GET | `/sales/{sale_id}/receipt` | Retrieve receipt data |

### 7.1 Sale Creation Request
`POST /sales`

Example:

```json
{
	"customer_id": null,
	"sale_source": "POS",
	"items": [
		{
			"product_id": "00000000-0000-0000-0000-000000000003",
			"quantity": 2,
			"unit_price": 950.00
		}
	],
	"payments": [
		{
			"amount": 1900.00,
			"payment_method": "CASH"
		}
	]
}
```

The example identifiers are placeholders.

The backend will independently verify product prices, discounts, applicable taxes and transaction totals.

The frontend must not be trusted as the source of authoritative financial calculations.

### 7.2 Sales Processing Rules

- Sales must belong to the authenticated business.
- Products must be valid and active.
- Available inventory must be checked.
- Negative stock must be prevented by default.
- Sale items must preserve historical product and price information.
- Inventory deductions and stock movements must be processed atomically.
- Payment records must be validated.
- Sale numbers must be unique within the business.
- The sale source must be recorded as either POS or MANUAL.

### 7.3 Sale Cancellation
Cancelling a completed sale must not simply delete its records.

The backend must apply an appropriate reversal process, including inventory adjustments and audit records.

---

## 8. Purchase Management Endpoints
These endpoints support purchasing and stock receiving.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/purchases` | Create a purchase |
| GET | `/purchases` | List purchases |
| GET | `/purchases/{purchase_id}` | Retrieve purchase details |
| POST | `/purchases/{purchase_id}/receive` | Receive purchased stock |
| POST | `/purchases/{purchase_id}/cancel` | Cancel a purchase |

Receiving stock must update inventory and create stock movement records in one database transaction.

---

## 9. Supplier Management Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/suppliers` | Create supplier |
| GET | `/suppliers` | List suppliers |
| GET | `/suppliers/{supplier_id}` | Retrieve supplier |
| PATCH | `/suppliers/{supplier_id}` | Update supplier |
| DELETE | `/suppliers/{supplier_id}` | Deactivate supplier |

Supplier records must be scoped to their respective businesses.

---

## 10. Customer Management Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/customers` | Create customer |
| GET | `/customers` | List customers |
| GET | `/customers/{customer_id}` | Retrieve customer |
| PATCH | `/customers/{customer_id}` | Update customer |
| DELETE | `/customers/{customer_id}` | Deactivate customer |

Customer records will be optional for ordinary walk-in sales.

---

## 11. Expense Management Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/expenses` | Record expense |
| GET | `/expenses` | List expenses |
| GET | `/expenses/{expense_id}` | Retrieve expense |
| PATCH | `/expenses/{expense_id}` | Update expense |
| DELETE | `/expenses/{expense_id}` | Deactivate expense |

Expense records must be associated with a business and created by an authorized user.

---

## 12. Dashboard and Analytics Endpoints
These endpoints provide information for the StockPilot dashboard.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/dashboard/summary` | Retrieve key business metrics |
| GET | `/analytics/sales` | Sales analytics |
| GET | `/analytics/products` | Product performance |
| GET | `/analytics/inventory` | Inventory analytics |
| GET | `/analytics/profit` | Profit estimates |
| GET | `/analytics/expenses` | Expense analytics |
| GET | `/reports/sales` | Sales report |
| GET | `/reports/inventory` | Inventory report |
| GET | `/reports/expenses` | Expense report |

Analytics endpoints will support date filters and other appropriate query parameters.

Example:

`GET /analytics/sales?start_date=2026-01-01&end_date=2026-01-31`

Reports must use consistent financial definitions and business-scoped data.

---

## 13. Data Export Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/exports/products` | Export product data |
| GET | `/exports/inventory` | Export inventory |
| GET | `/exports/sales` | Export sales |
| GET | `/exports/expenses` | Export expenses |

CSV exports will be supported in the initial implementation.

Export operations must respect business membership and role permissions.

---

## 14. Standard API Response Formats

### 14.1 Successful Response
Example:

```json
{
	"success": true,
	"message": "Product created successfully",
	"data": {
		"id": "00000000-0000-0000-0000-000000000004",
		"name": "Wireless Mouse",
		"sku": "ELEC-001"
	}
}
```

### 14.2 Error Response
Example:

```json
{
	"success": false,
	"message": "Product not found",
	"error": {
		"code": "PRODUCT_NOT_FOUND",
		"details": []
	}
}
```

Response formats will be consistent across the application.

---

## 15. HTTP Status Codes

| Status Code | Meaning |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 204 | Successful request with no response body |
| 400 | Invalid request |
| 401 | Authentication required |
| 403 | Permission denied |
| 404 | Resource not found |
| 409 | Resource conflict |
| 422 | Validation error |
| 429 | Too many requests |
| 500 | Internal server error |

Sensitive internal details must not be exposed in production error responses.

---

## 16. Pagination, Filtering and Sorting
List endpoints will support pagination.

Example:

`GET /products?page=1&page_size=20`

Supported query parameters may include:

- `page`
- `page_size`
- `search`
- `sort_by`
- `sort_order`
- `start_date`
- `end_date`
- `category_id`
- `status`

The backend will enforce reasonable maximum page sizes.

### 16.1 Paginated Response
Example:

```json
{
	"success": true,
	"data": [],
	"pagination": {
		"page": 1,
		"page_size": 20,
		"total_items": 100,
		"total_pages": 5
	}
}
```

---

## 17. Security Requirements
The API must enforce:

- Token-based authentication.
- Role-based authorization.
- Business membership validation.
- Business data isolation.
- Request validation.
- Secure password handling.
- Rate limiting for sensitive endpoints.
- HTTPS in production.
- Secure handling of authentication tokens.
- Protection against SQL injection.
- Audit logging for sensitive operations.

Business identifiers supplied by clients must never be treated as proof of authorization.

All business-owned resources must be checked against the authenticated user's authorized business context.

---

## 18. API Documentation
FastAPI will generate interactive API documentation.

The development environment will expose:

- Swagger UI at `/docs`.
- ReDoc at `/redoc`.
- OpenAPI schema at `/openapi.json`.

These tools will support API development, testing and integration.

Production access to interactive documentation may be restricted according to deployment security requirements.

---

## 19. Future API Enhancements
Future releases may introduce:

- M-Pesa payment integration.
- Barcode scanning endpoints.
- Multi-branch inventory management.
- Warehouse management.
- Advanced forecasting endpoints.
- Notification services.
- Webhooks.
- Mobile application APIs.
- Offline synchronization.

---

## 20. Document Status
This document defines the initial REST API specification for StockPilot.

The API will be implemented using FastAPI and must follow the security, data integrity and architectural principles established in the other project documents.

API changes should be documented and reviewed as development progresses.

**End of Document.**
