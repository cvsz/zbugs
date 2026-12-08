# Shop.zeaz.dev Deployment and Operations

## Architecture

```text
Internet -> Cloudflare DNS/TLS/WAF/Access -> existing Tunnel
  -> http://127.0.0.1:8088 (Nginx storefront + /admin)
       -> private app-ingress network -> FastAPI
             -> private data network -> PostgreSQL 17
             -> API-only egress network -> Stripe HTTPS API
```

Only Nginx is published and binds to loopback, running as UID/GID 101 with UID-owned tmpfs paths. PostgreSQL and FastAPI have no host-published ports. Nginx and FastAPI share a dedicated app-ingress bridge network; PostgreSQL is isolated on an internal data network shared only with FastAPI. FastAPI alone joins a separate egress network for Stripe HTTPS. The browser catalog is database-backed; admin product UI is at `/admin/`.

## Deploy

Prerequisites: Docker Engine + Compose v2, persistent disk, existing ZEAZDEV Cloudflare Tunnel, and authorization to add the hostname.

```bash
cp .env.shop.example .env.shop
# Generate two independent secrets; set POSTGRES_PASSWORD and SHOP_ADMIN_API_KEY separately.
openssl rand -hex 32
openssl rand -hex 32
chmod 600 .env.shop
docker compose --env-file .env.shop -f docker-compose.shop.yml config
docker compose --env-file .env.shop -f docker-compose.shop.yml build
docker compose --env-file .env.shop -f docker-compose.shop.yml up -d
docker compose --env-file .env.shop -f docker-compose.shop.yml ps
curl --fail http://127.0.0.1:8088/healthz
curl --fail http://127.0.0.1:8088/api/healthz
curl --fail http://127.0.0.1:8088/api/catalog
curl --fail http://127.0.0.1:8088/api/commerce/status
```

API container runs `alembic upgrade head` before startup. PostgreSQL persists in `shop-postgres`. Keep `.env.shop` outside Git and back it up securely.

## Admin and product operations

1. Generate unique secrets and keep `.env.shop` mode 0600.
2. Configure Cloudflare Access self-hosted applications for `shop.zeaz.dev/admin*` and `shop.zeaz.dev/api/admin*`; allow only named ZEAZDEV operator identities. Verify Access enforcement from a logged-out browser before entering the API key.
3. Open `https://shop.zeaz.dev/admin/`, enter `SHOP_ADMIN_API_KEY`, then create product drafts.
4. Publish only after verifying seller authority, product rights, description, SKU, price, currency, stock, safety and applicable consumer terms. Prices use integer minor units (THB satang).
5. Admin API uses `X-Shop-Admin-Key`; do not expose the key in tickets, logs or chat. The UI keeps it in page memory only.

Catalog starts empty by design. No product, price, stock or sales claim is fabricated.

## Stripe Checkout integration

### Implemented server-side flow

- `POST /api/checkout/session` accepts only product IDs and quantities; prices and names are loaded from the database.
- Client must send a random `Idempotency-Key`. The server creates an order and reserves stock in a database transaction, then creates a Stripe Checkout Session with a stable Stripe idempotency key.
- Stripe Checkout collects billing address, email and shipping address. Shipping rate IDs and allowed countries are server configuration; clients cannot choose arbitrary prices, tax or shipping amounts.
- Stripe Automatic Tax is enabled for Checkout only when the merchant explicitly configures it.
- `POST /api/webhooks/stripe` verifies the Stripe signature against the unmodified request body, deduplicates event IDs with a PostgreSQL primary key, and applies state transitions transactionally.
- Paid events are reconciled against order ID, Checkout Session ID, currency and pre-shipping/tax subtotal. A mismatch is flagged for manual review; it is never fulfilled automatically.
- Paid orders decrement reserved and on-hand inventory once. Failed/expired Checkout Sessions release reservations. A payment arriving after a terminal state is recorded as paid but flagged for manual review.
- Checkout Sessions expire after 35 minutes (with margin above Stripe's minimum expiry window). The Nginx ingress rate-limits session creation. Cloudflare edge rate limiting is still required.

### Stripe Dashboard setup (Test Mode first)

1. Create/verify the ZEAZDEV Stripe account and complete the business verification requirements.
2. In Stripe Test Mode, create shipping rates for each shipping option the business is prepared to offer. Put the resulting `shr_...` IDs in `STRIPE_SHIPPING_RATE_IDS`.
3. Configure the actual shipping countries in `STRIPE_ALLOWED_SHIPPING_COUNTRIES` as ISO 3166-1 alpha-2 codes. Do not copy a country list without confirming the seller's fulfilment area.
4. Enable Stripe Tax and complete the required tax registration/configuration before setting `STRIPE_AUTOMATIC_TAX_ENABLED=true`.
5. Create a Test Mode webhook endpoint at `https://shop.zeaz.dev/api/webhooks/stripe`. Subscribe to:
   - `checkout.session.completed`
   - `checkout.session.async_payment_succeeded`
   - `checkout.session.async_payment_failed`
   - `checkout.session.expired`
   - `refund.updated`
   - `refund.failed`
6. Store the Test Mode secret key in `STRIPE_SECRET_KEY` and the endpoint signing secret in `STRIPE_WEBHOOK_SECRET`. Both must remain server-side. Never put them in Git, frontend JavaScript, tickets or chat.
7. After shipping rates, tax, privacy notice, seller authority and customer support process are verified, set the four checkout flags to `true` in the server's private `.env.shop` for Test Mode only. Restart the API and confirm `/api/commerce/status` reports checkout enabled.
8. Use Stripe test cards and the Stripe CLI to test successful payment, decline, expired session, duplicate webhook delivery and replay. Confirm one paid order, one inventory decrement, and no double processing.
9. Do not switch to Live Mode until a separately approved production change. Live mode additionally requires `ALLOW_LIVE_PAYMENTS=true` and `COMMERCE_LAUNCH_APPROVED=true`, as well as an `sk_live_...` key and live webhook secret.

Example local webhook forwarding:

```bash
stripe listen --forward-to localhost:8088/api/webhooks/stripe
```

Use the signing secret printed by the Stripe CLI only in the local Test Mode environment. Never reuse a Test Mode webhook secret in Live Mode.

### Important limitations / manual operations

- Admin order operations and carrier/tracking updates are implemented. Stripe full/partial refund requests are supported with idempotency and webhook reconciliation. Disputes/chargebacks and automated payment reconciliation are not implemented. Do not ship goods solely from the success redirect; only verified webhook payment state is authoritative.
- Orders that have a payment/inventory mismatch are marked `manual_review_required`; an operator must reconcile them in Stripe and the database before fulfillment. No automatic fulfillment worker exists.
- If Stripe API creation returns a definite error, the pending order is cancelled and its inventory reservation released. If a network failure occurs after Stripe created a session but before the response was received, reconcile the order in Stripe before retrying with a new idempotency key.
- Customer email and shipping address are stored on the order after a signed webhook. A privacy notice, retention period, deletion process, access audit and lawful basis must be approved before enabling customer-data collection.
- Automatic tax requires Stripe Tax activation and appropriate registrations. Shipping rates must reflect the seller's actual service areas and costs. These are merchant configuration, not code defaults.

Official references:
- [Stripe Checkout Sessions](https://docs.stripe.com/payments/checkout)
- [Stripe Checkout fulfillment and asynchronous payment events](https://docs.stripe.com/checkout/fulfillment)
- [Stripe webhook signature verification](https://docs.stripe.com/webhooks)
- [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [Stripe Tax in Checkout](https://docs.stripe.com/tax/checkout)
- [Stripe global availability](https://stripe.com/global)
- [Thailand supported payment methods and currencies](https://support.stripe.com/questions/supported-payment-methods-currencies-and-businesses-for-stripe-accounts-in-thailand?locale=en-GB)

## Cloudflare Tunnel

Add a published application route to the existing tunnel:
- Hostname: `shop.zeaz.dev`
- Service: HTTP
- URL: `http://localhost:8088`

Cloudflare maps the public hostname to a local service and creates the tunnel DNS record when adding the dashboard route. Preserve sibling hostnames and keep catch-all last for locally managed ingress. Configure edge rate limits for `/api/checkout/session` and Access for admin paths. Do not expose the origin IP or open port 8088 to LAN/WAN.

## Verification and operations

```bash
docker compose --env-file .env.shop -f docker-compose.shop.yml logs --tail=200 -f
docker compose --env-file .env.shop -f docker-compose.shop.yml exec db pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"
docker compose --env-file .env.shop -f docker-compose.shop.yml exec api alembic current
docker compose --env-file .env.shop -f docker-compose.shop.yml restart
```

Back up PostgreSQL with consistent `pg_dump`, encrypt off-host, define RPO/RTO and perform restore drills before order data. Monitor container health, disk, database connections, 5xx rate and Tunnel health. Maintain incident contact and rollback procedure.

## Release gates

| Gate | State |
|---|---|
| DB-backed catalog + admin API/UI | Verified by backend and Compose smoke CI on current head |
| Repository baseline, CodeQL and Dependency Review | Passed on current head |\n| Stripe Checkout Session creation | Implemented; Test Mode E2E pending |
| Stripe signature verification + event dedupe | Implemented; Test Mode webhook E2E pending |
| Idempotent order and inventory state transitions | Implemented; concurrency/load testing pending |
| Refunds, disputes and reconciliation | Not implemented |
| Fulfillment and shipment tracking | Not implemented |
| Stripe merchant account / credentials | Owner setup required |
| Shipping rates, allowed countries and Stripe Tax | Merchant configuration required |
| Privacy notice, retention and seller terms | Owner/legal approval required |
| Cloudflare Tunnel / DNS / TLS | Not configured or verified |
| Cloudflare Access admin policy | Documented; not configured or verified |
| Production deployment | Not performed |


## Order operations and fulfillment

The admin API exposes:
- `GET /api/admin/orders?limit=100` for recent orders (optional status filter).
- `GET /api/admin/orders/{order_id}` for order details and audit history.
- `PATCH /api/admin/orders/{order_id}` for guarded processing/fulfillment transitions and carrier/tracking updates.

Only paid orders can move to processing. Fulfillment requires a carrier and tracking number. Orders flagged for payment/inventory reconciliation cannot be fulfilled through this API. Every accepted operation writes an order audit event. The current shared admin API key does not provide individual operator identity or fine-grained RBAC; keep the admin paths behind Cloudflare Access and restrict access to named operators.

Migration `0004_order_operations` adds shipment metadata, refund accounting placeholder and order audit events. Refund execution, partial refunds, disputes and automated reconciliation are not implemented by this migration.


### Refund operations

The admin endpoint `POST /api/admin/orders/{order_id}/refund` accepts an optional `amount_minor` and a Stripe-supported reason. It requires a unique `Idempotency-Key`, checks the remaining paid balance including pending refunds, stores the refund attempt before contacting Stripe, and uses a stable Stripe idempotency key. Ambiguous provider failures remain pending and flag the order for manual review. Stripe `refund.updated` and `refund.failed` webhook events update the durable refund record and cumulative refunded amount. Inventory is not automatically restocked after a refund; returned goods must be inspected and restocked through a separately controlled process.

Subscribe the Stripe webhook endpoint to `refund.updated` and `refund.failed` in addition to Checkout Session events. Refunds are real financial actions against the configured Stripe account; restrict the admin UI/API with Cloudflare Access and grant refund authority only to authorized operators. Refund execution has unit coverage but has not yet been verified against a real Stripe Test Mode account.
