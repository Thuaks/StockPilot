# StockPilot

## Software Requirements Specification (SRS)
**Project:** StockPilot – Smart Inventory & Business Intelligence Platform
**Document Version:** 1.0
**Status:** Initial Specification
**Date:** December 2026
**Target Market:** Small and Medium-Sized Enterprises (SMEs) in Kenya

---

## 1. Introduction

### 1.1 Purpose
This document defines the functional and non-functional requirements of StockPilot, a cloud-based inventory and business management platform designed for small and medium-sized businesses.

It serves as the primary reference for the design, development, testing and deployment of the application.

### 1.2 Product Scope
StockPilot will provide businesses with a centralised platform for managing inventory, sales, purchases, suppliers, customers, expenses and business performance.

The platform will support multiple businesses operating independently within a shared cloud application.

Each business will have its own users, products, transactions and business records.

### 1.3 Product Objectives
The main objectives are to:

1. Simplify inventory and stock management.
2. Improve sales and purchase tracking.
3. Provide accurate business performance reports.
4. Reduce errors associated with manual record keeping.
5. Improve visibility of stock levels and product performance.
6. Support data-driven business decisions.
7. Provide an affordable and accessible business management solution.

### 1.4 Intended Audience
This document is intended for:

- Software developers.
- System architects.
- Database designers.
- UI/UX designers.
- Software testers.
- Project stakeholders.

---

## 2. Overall Product Description

### 2.1 Product Perspective
StockPilot is a standalone, cloud-based Software as a Service (SaaS) application.

Users will access the platform through a web browser without needing to install the application locally.

The system will consist of:

- A React frontend.
- A Python FastAPI backend.
- A PostgreSQL database.
- An analytics and reporting layer.

### 2.2 Target Users
The platform targets different categories of Kenyan SMEs, including:

- Retail shops.
- Electronics stores.
- Clothing boutiques.
- Mini-supermarkets.
- Wholesalers.
- Distributors.

### 2.3 User Classes
**Business Owner**

Responsible for managing the business account, employees, settings, finances and overall operations.

**Manager**

Responsible for supervising daily operations, managing inventory, recording transactions and accessing authorised reports.

**Staff**

Responsible for performing assigned operational activities such as recording sales and checking stock.

**Platform Administrator**

Responsible for platform-level administration, account support and system monitoring. This role is separate from individual business accounts.

### 2.4 Operating Environment

- Operating system: Windows, Linux, macOS, Android and iOS through supported browsers.
- Frontend: React and JavaScript.
- Styling: Tailwind CSS.
- Backend: Python 3.11+ and FastAPI.
- Database: PostgreSQL.
- Communication: HTTPS and REST APIs.
- Deployment: Cloud hosting.

---

## 3. Functional Requirements

### FR-01: Authentication and Access Control
The system shall:

- Allow users to register and log in.
- Allow users to log out securely.
- Support password hashing.
- Support secure session management.
- Enforce role-based permissions.
- Restrict access to unauthorised resources.
- Associate users with one or more business accounts where authorised.
- Support secure password recovery.

### FR-02: Business Management
The system shall:

- Allow users to create a business profile.
- Store business name and contact information.
- Support business category selection.
- Support business-specific configuration.
- Allow authorised owners to manage business settings.
- Maintain isolation between different businesses.

### FR-03: Product Management
The system shall:

- Allow authorised users to add products.
- Allow products to be edited and archived.
- Assign products to categories.
- Store product names, descriptions and SKU codes.
- Store purchase and selling prices.
- Define minimum stock levels.
- Support product search and filtering.
- Support CSV import and export.

### FR-04: Inventory Management
The system shall:

- Track available product quantities.
- Record stock received.
- Record stock sold.
- Record damaged, lost or adjusted stock.
- Maintain a history of stock movements.
- Generate low-stock notifications.
- Prevent unauthorised stock adjustments.
- Preserve inventory transaction history.

### FR-05: Sales Management
The system shall:

- Support point-of-sale transactions.
- Support manual sales recording.
- Allow users to add multiple products to a sale.
- Calculate transaction totals.
- Record payment information.
- Associate sales with customers where applicable.
- Update stock after successful sales.
- Generate unique transaction references.
- Maintain sales history.
- Support transaction cancellation or reversal through controlled procedures.

### FR-06: Purchase Management
The system shall:

- Allow users to record purchases.
- Associate purchases with suppliers.
- Record purchased products and quantities.
- Record purchase costs.
- Support stock receiving.
- Maintain purchase history.

### FR-07: Supplier Management
The system shall:

- Allow users to register suppliers.
- Store supplier contact information.
- Allow supplier records to be updated.
- Associate suppliers with purchases.
- Display supplier purchase history.

### FR-08: Customer Management
The system shall:

- Allow users to register customers.
- Store customer contact information.
- Associate customers with sales.
- Display customer purchase history.
- Support customer search.

### FR-09: Expense Management
The system shall:

- Allow authorised users to record expenses.
- Categorise expenses.
- Store expense amounts and dates.
- Store descriptions and payment methods.
- Support expense editing with audit history.
- Generate expense reports.

### FR-10: Dashboard and Analytics
The system shall display:

- Total sales revenue.
- Total number of sales.
- Estimated gross profit.
- Recorded operating expenses.
- Estimated net profit.
- Current inventory value.
- Low-stock product count.
- Recent transactions.
- Best-selling products.
- Sales trends.
All financial indicators must use clearly defined calculation methods.

### FR-11: Reporting and Data Export
The system shall:

- Generate sales reports.
- Generate inventory reports.
- Generate purchase reports.
- Generate expense reports.
- Support date-based filtering.
- Support CSV export.
- Restrict financial reports according to user permissions.

---

## 4. Non-Functional Requirements

### NFR-01: Security

- All communication must use HTTPS in production.
- Passwords must be securely hashed using an appropriate password-hashing algorithm.
- The backend must validate and authorise every protected request.
- Business data must be isolated between tenants.
- Sensitive information must not be exposed in application logs.
- Database access must use secure credentials.

### NFR-02: Performance

- Common application operations should respond efficiently.
- Database queries should be indexed appropriately.
- Large datasets should support pagination.
- Dashboard queries should avoid unnecessary database operations.

### NFR-03: Usability

- The interface must be intuitive.
- Navigation must remain consistent.
- Forms must provide clear validation messages.
- Important actions must provide feedback.
- The interface must support different screen sizes.

### NFR-04: Reliability

- Financial and inventory transactions must maintain database consistency.
- Failed transactions must not leave incomplete stock updates.
- The system must support database backups.
- Errors must be logged appropriately.

### NFR-05: Scalability

- The architecture must accommodate increasing numbers of businesses and transactions.
- Application modules should be independently maintainable.
- Database performance must be considered as records grow.

### NFR-06: Maintainability

- Source code must follow consistent coding standards.
- Business logic must be separated from presentation logic.
- APIs must be documented.
- Automated tests must cover important application behaviour.

---

## 5. Business Rules
The following rules govern the application's business operations.

**BR-01: Business isolation**

A user must only access business data belonging to a business account in which they have authorised membership.

**BR-02: Product uniqueness**

A product SKU must be unique within its business account.

**BR-03: Stock integrity**

Stock movements must be recorded whenever inventory quantities change.

**BR-04: Sales integrity**

A completed sale must update inventory and create corresponding transaction records atomically.

**BR-05: Negative inventory**

Negative stock must be prevented by default. Any future allowance must be explicitly configured by the business owner.

**BR-06: Financial accuracy**

Monetary values must use decimal-based calculations rather than floating-point arithmetic.

**BR-07: Historical records**

Completed transactions must preserve the product description, quantity and unit price applicable when the transaction occurred.

**BR-08: Permissions**

Users must only perform actions permitted by their assigned roles and business membership.

**BR-09: Auditability**

Important business operations must be traceable through audit records.

**BR-10: Currency**

Kenyan Shillings (KES) will be the default currency, with the architecture allowing future currency configuration.

---

## 6. Data Requirements
The system will maintain records for:

- Businesses.
- Users.
- Business memberships.
- Products.
- Categories.
- Inventory balances.
- Stock movements.
- Sales.
- Sale items.
- Payments.
- Purchases.
- Purchase items.
- Suppliers.
- Customers.
- Expenses.
- Audit logs.
All business-owned records must be associated with the appropriate business account.

Financial records must retain sufficient historical information for accurate reporting.

---

## 7. External Interface Requirements

### 7.1 User Interface
The frontend shall provide:

- Authentication screens.
- Business onboarding screens.
- Dashboard.
- Inventory management interface.
- Point-of-sale interface.
- Sales and purchase management.
- Supplier and customer management.
- Expense management.
- Reports and analytics.
- User and business settings.

### 7.2 Software Interfaces
The frontend shall communicate with the backend through REST APIs.

The backend shall communicate with PostgreSQL through an ORM and database driver.

### 7.3 Future Integrations
The architecture should accommodate:

- M-Pesa payment integration.
- Email notifications.
- SMS notifications.
- Barcode scanners.
- External accounting systems.
These integrations are not required for the initial MVP.

---

## 8. Constraints and Assumptions

### 8.1 Constraints

- The initial application will be web-based.
- PostgreSQL will serve as the primary database.
- The first release will target Kenyan SMEs.
- Internet connectivity will be required for normal cloud operation.
- Advanced forecasting will not be part of the initial MVP.

### 8.2 Assumptions

- Businesses have access to an internet-enabled device.
- Users have basic computer or smartphone skills.
- Businesses are responsible for entering accurate operational data.
- Each business will configure its own users and permissions.
- Tax-related functionality will require further validation against applicable Kenyan requirements before production use.

---

## 9. MVP Acceptance Criteria
The initial release will be considered functionally acceptable when:

1. A business owner can register and create a business profile.
2. Users can log in and access authorised business accounts.
3. Different businesses cannot access each other's data.
4. Products and categories can be created and managed.
5. Inventory balances update correctly.
6. Stock movements are recorded.
7. Sales can be recorded manually and through POS.
8. Completed sales update stock correctly.
9. Purchases and stock receiving work correctly.
10. Suppliers and customers can be managed.
11. Expenses can be recorded and reported.
12. The dashboard displays accurate business metrics.
13. Reports can be filtered and exported.
14. Automated tests verify critical business operations.
15. The application can be deployed to a cloud environment.

---

## 10. Future Enhancements
Potential future releases may include:

- Machine-learning-based sales forecasting.
- Advanced business intelligence.
- Multi-branch and warehouse management.
- M-Pesa integration.
- Barcode scanning.
- Automated invoice generation.
- Advanced purchase order management.
- Mobile application support.
- Offline transaction support.
- Advanced financial analytics.

---

## 11. Document Status
This specification establishes the initial functional and technical requirements for StockPilot.

Changes to scope, functionality or architecture should be documented and reviewed before implementation.

**End of Document.**
