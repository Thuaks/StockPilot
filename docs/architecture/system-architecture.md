 # StockPilot

## System Architecture Document
**Project:** StockPilot
**Document:** System Architecture
**Version:** 1.0
**Status:** Initial Architecture Design
**Architecture Style:** Modular Monolith
**Deployment Model:** Cloud-Based Multi-Tenant SaaS

---

## 1. Introduction

### 1.1 Purpose
This document describes the technical architecture of StockPilot. It defines the major system components, their responsibilities, communication patterns, security boundaries and deployment approach.

The architecture will guide development and ensure the platform remains secure, maintainable, scalable and suitable for different types of small and medium-sized businesses.

### 1.2 Architecture Objectives
The architecture aims to:

- Support multiple businesses on a single SaaS platform.
- Keep each business's data isolated and secure.
- Provide a responsive and intuitive user interface.
- Support both manual sales recording and POS transactions.
- Maintain accurate inventory and financial records.
- Support future integrations such as M-Pesa.
- Allow individual modules to evolve without requiring a complete system redesign.

---

## 2. Architecture Overview
StockPilot will use a three-tier architecture consisting of:

1. Presentation Layer – React frontend.
2. Application Layer – Python FastAPI backend.
3. Data Layer – PostgreSQL database.
The frontend communicates with the backend through RESTful APIs over HTTPS.

The backend validates requests, enforces business rules, manages permissions and communicates with the database.

The database stores business information, user accounts, inventory records, transactions and analytics-related data.

### 2.1 High-Level Architecture

```
		     USERS
			 |
			 |
		 HTTPS CONNECTION
			 |
			 v
	  +----------------------+
	  |   REACT FRONTEND     |
	  |                      |
	  | Dashboard            |
	  | Inventory            |
	  | Sales / POS          |
	  | Purchases            |
	  | Reports              |
	  +----------------------+
			 |
			 | REST API
			 v
	  +----------------------+
	  |   FASTAPI BACKEND    |
	  |                      |
	  | Authentication       |
	  | Business Management  |
	  | Inventory Services   |
	  | Sales Services        |
	  | Purchase Services    |
	  | Analytics Services   |
	  +----------------------+
			 |
			 | SQLAlchemy ORM
			 v
	  +----------------------+
	  |  POSTGRESQL DATABASE |
	  |                      |
	  | Businesses           |
	  | Users                |
	  | Products             |
	  | Inventory            |
	  | Sales                |
	  | Purchases            |
	  | Expenses             |
	  +----------------------+
```

---

## 3. Technology Stack

Component | Technology | Responsibility

Frontend | React | User interface

Programming Language | JavaScript | Frontend development

Styling | Tailwind CSS | UI styling

Backend | FastAPI | API and business logic

Backend Language | Python 3.11+ | Backend development

Database | PostgreSQL | Data persistence

ORM | SQLAlchemy | Database operations

Validation | Pydantic | Request and data validation

Analytics | Pandas, NumPy | Data processing

Machine Learning | Scikit-learn | Future forecasting

Version Control | Git | Source control

Repository | GitHub | Project hosting

---

## 4. Frontend Architecture
The frontend will be developed using React and JavaScript.

It will provide the main interface through which business owners, managers and staff interact with StockPilot.

### 4.1 Main Frontend Modules

- Authentication and registration.
- Business onboarding.
- Dashboard and analytics.
- Product management.
- Inventory management.
- Point of Sale (POS).
- Sales management.
- Purchase management.
- Supplier management.
- Customer management.
- Expense tracking.
- Reports and settings.

### 4.2 Frontend Responsibilities
The frontend will:

- Display business information and analytics.
- Provide forms for recording transactions.
- Validate user input before submission.
- Communicate with backend APIs.
- Display success messages and errors.
- Restrict navigation based on user permissions.
- Support desktop, tablet and mobile layouts.
Frontend permission checks improve the user experience but do not replace backend authorization.

---

## 5. Backend Architecture
The backend will use FastAPI and follow a modular monolithic architecture.

Each business domain will have its own logical module while sharing the same application and database infrastructure.

### 5.1 Backend Modules

Module | Responsibility

Authentication | Login, registration and token management

Users | User accounts and profiles

Businesses | Business registration and configuration

Products | Product and category management

Inventory | Stock levels and stock movements

Sales | Sales transactions and POS

Purchases | Purchase records and stock receiving

Suppliers | Supplier management

Customers | Customer records

Expenses | Business expense tracking

Analytics | Business performance calculations

Reports | Report generation and exports

Audit | Recording important system activities

### 5.2 Backend Responsibilities
The backend will:

- Authenticate users.
- Authorize requests based on roles and permissions.
- Enforce business data isolation.
- Validate incoming information.
- Apply business rules.
- Process sales and purchases.
- Maintain accurate stock records.
- Generate reports and analytics.
- Record important activities in audit logs.

---

## 6. Database Architecture
StockPilot will use PostgreSQL as its primary relational database.

The initial implementation will use a shared database and shared schema for multiple businesses.

Each business-owned record will be associated with a `business_id`.

This allows multiple businesses to use the same platform while maintaining logical separation of their data.

### 6.1 Core Database Entities

- Businesses
- Users
- Business Memberships
- Roles
- Products
- Categories
- Inventory
- Stock Movements
- Sales
- Sale Items
- Payments
- Purchases
- Purchase Items
- Suppliers
- Customers
- Expenses
- Audit Logs

### 6.2 Data Integrity
The database design will enforce:

- Primary key constraints.
- Foreign key relationships.
- Appropriate unique constraints.
- Non-negative inventory rules.
- Decimal-based financial values.
- Transactional consistency.
Sales and their corresponding inventory deductions must be processed within a single database transaction.

If a sale fails, the associated stock changes must also be rolled back.

---

## 7. Multi-Tenant Architecture
StockPilot will operate as a multi-tenant SaaS platform.

A tenant represents an individual business using StockPilot.

Multiple businesses will share the application infrastructure and PostgreSQL database.

However, each business must only access its own records.

### 7.1 Tenant Identification
Every authenticated request involving business data must be associated with an authorized business context.

The backend will verify that the authenticated user belongs to the selected business before processing the request.

### 7.2 Data Isolation
Data isolation will be enforced through:

- Business membership validation.
- Backend authorization checks.
- Business-scoped database queries.
- Appropriate database constraints.
- PostgreSQL Row-Level Security where appropriate.
A user must never gain access to another business's records by changing an identifier in an API request.

---

## 8. Authentication and Authorization
StockPilot will implement secure authentication and role-based access control.

### 8.1 User Roles
**Owner**

- Full control over their business.
- Manage users and permissions.
- Access financial reports.
- Manage business settings.
**Manager**

- Manage products and inventory.
- Record sales and purchases.
- Manage customers and suppliers.
- View business reports according to permissions.
**Staff**

- Perform assigned operational tasks.
- Record authorized sales.
- Access permitted inventory information.
- Cannot access restricted management functions.
**Platform Administrator**

- Manage the StockPilot platform.
- Support business accounts.
- Monitor platform-level operations.
- Cannot automatically access private business data without an authorized support process.

### 8.2 Authentication Approach
The backend will use secure token-based authentication.

Passwords will be securely hashed rather than stored in plain text.

Protected API endpoints will require valid authentication and authorization.

---

## 9. Transaction Processing Architecture
StockPilot must maintain consistency between business transactions and inventory records.

### 9.1 Sales Processing
Both manual sales and POS sales will use the same backend sales processing service.

The process will:

1. Receive the sales request.
2. Authenticate the user.
3. Verify business membership and permissions.
4. Validate the products and quantities.
5. Check available stock.
6. Calculate transaction totals.
7. Create the sale and sale items.
8. Record payment information.
9. Deduct inventory.
10. Create stock movement records.
11. Commit the database transaction.
All database changes must succeed together.

If any critical step fails, the transaction must be rolled back.

### 9.2 Purchase Processing
Purchase processing will follow a similar transactional approach.

When stock is received:

- Purchase records are created.
- Purchase items are recorded.
- Inventory quantities are increased.
- Stock movement records are created.

---

## 10. Analytics Architecture
StockPilot will include a dedicated analytics module.

The initial analytics implementation will use database queries and Python data-processing libraries.

Pandas and NumPy will support data analysis and calculations.

Scikit-learn will be introduced in a future phase for machine-learning-based sales forecasting.

### 10.1 Initial Analytics
The dashboard will provide:

- Total sales revenue.
- Estimated gross profit.
- Total expenses.
- Net profit estimates.
- Product performance.
- Stock valuation.
- Low-stock indicators.
- Sales trends.
Analytics calculations must use clearly defined financial rules and must not confuse revenue, profit and cash received.

### 10.2 Future Analytics
Future enhancements may include:

- Sales forecasting.
- Demand prediction.
- Product performance analysis.
- Seasonal sales patterns.
- Business performance comparisons.

---

## 11. Security Architecture
Security will be incorporated throughout the application.

Key security measures include:

- HTTPS communication.
- Password hashing.
- Token-based authentication.
- Role-based authorization.
- Multi-tenant data isolation.
- Input validation.
- Protection against SQL injection.
- Secure environment variable management.
- Audit logging.
- Database backups.
Sensitive credentials must never be committed to GitHub.

---

## 12. Deployment Architecture
StockPilot will be deployed as a cloud-based SaaS application.

The initial deployment will separate the frontend, backend and database services.

### 12.1 Deployment Components

Component | Proposed Deployment

Frontend | Vercel or equivalent

Backend | Render or equivalent

Database | Managed PostgreSQL

Source Code | GitHub

Configuration | Environment variables
These are proposed hosting choices and may change during deployment planning.

### 12.2 Deployment Requirements

- Production HTTPS.
- Secure database connections.
- Environment-specific configuration.
- Automated or scheduled database backups.
- Application logging.
- Error monitoring.
- Database migration management.

---

## 13. Scalability and Future Development
The modular monolithic architecture will allow StockPilot to grow without introducing unnecessary complexity during the MVP stage.

Future improvements may include:

- Redis caching.
- Background task processing.
- Dedicated analytics services.
- Multiple warehouses and branches.
- M-Pesa integration.
- Barcode scanning.
- Mobile applications.
- Microservices if future scale and operational requirements justify them.

---

## 14. Architecture Decisions Summary

Decision | Selected Approach

Architecture style | Modular Monolith

Deployment | Cloud SaaS

Frontend | React

Backend | FastAPI

Database | PostgreSQL

Database model | Shared database and schema

Tenant isolation | Business-scoped access controls

API style | REST

Sales recording | Manual and POS

Authentication | Token-based

Authorization | Role-based access control

Financial precision | Decimal values

Analytics | Python data-processing stack

---

## 15. Document Status
This document defines the initial technical architecture for StockPilot.

Implementation must follow the architectural principles and security requirements described here.

Architecture changes should be documented and reviewed as the project evolves.

**End of Document.**
