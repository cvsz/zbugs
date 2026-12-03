# Data Model

## Core entities

- products, product_media, product_variants, prices
- inventory_items, inventory_reservations, preorder_allocations
- customers, customer_addresses
- carts, cart_items, checkout_sessions
- orders, order_items, order_events
- payments, payment_events, refunds
- shipments, shipment_items, tracking_events
- support_tickets, promotions
- users, roles, user_roles, sessions
- audit_logs, idempotency_records, webhook_events
- notification_jobs

## Data rules

- UUID identifiers; unique SKU and human-readable order number.
- Monetary amounts stored as integer minor units or NUMERIC with currency code.
- Order items store immutable product/variant/price snapshots.
- Unique provider event ID per provider account/environment.
- Idempotency keys scoped by operation and principal.
- Inventory reservation updates occur inside database transactions.
- Foreign keys and unique constraints enforce invariants where possible.
- Use soft deletion only where justified; financial/audit history is retained.
- Minimize PII, define retention/deletion policy, and avoid PII in logs.

## Tenant model

Initial deployment may be single-merchant. Do not imply multi-tenant isolation until merchant/tenant identifiers, authorization checks, query scoping, and isolation tests are implemented. If multi-tenant scope is later adopted, tenant context must be enforced server-side on every data access path.
