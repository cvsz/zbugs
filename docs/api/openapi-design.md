# API Design

Base path: `/api/v1`. All request/response schemas are versioned and validated with Pydantic. Return consistent error envelopes with correlation IDs; never expose stack traces or provider secrets.

## Public
- `GET /products`
- `GET /products/{slug}`
- `GET /shipping/countries` (only verified destinations)
- `POST /carts`
- `GET /carts/{id}`
- `POST /carts/{id}/items`
- `PATCH /carts/{id}/items/{item_id}`
- `DELETE /carts/{id}/items/{item_id}`
- `POST /checkout/sessions`
- `GET /orders/{order_number}` only with customer auth or scoped high-entropy access token
- `POST /support/tickets`

## Customer
- `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `POST /auth/forgot-password`
- `GET /me`, `GET /me/orders`, `GET /me/addresses`

## Admin
- `GET /admin/dashboard`
- `POST/PATCH /admin/products`
- `GET /admin/orders`, `PATCH /admin/orders/{id}`
- `POST /admin/orders/{id}/fulfillments`
- `POST /admin/orders/{id}/refunds`
- `GET /admin/customers`, `GET /admin/reports/sales`, `GET /admin/audit-logs`

Every admin endpoint requires server-side role and object-level authorization. Avoid broad list endpoints without pagination, filtering, and export controls.

## Payment provider port

Define a provider interface with operations to create a hosted checkout, verify webhook signatures using raw bytes, refund a payment, and retrieve authoritative payment status. Provider-specific SDKs stay behind the adapter. Redirect completion is never authoritative.

## API controls

- Idempotency keys on checkout, payment, refund, and other retryable mutations.
- Rate limits on authentication, checkout, order lookup, support, and webhook endpoints.
- Strict request size/time limits and schema validation.
- No secrets or full payment payloads in error responses/logs.
- OpenAPI contract tests and authorization tests for every protected route.
