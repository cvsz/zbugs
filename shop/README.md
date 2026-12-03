# ZEAZ Shop

Storefront and Stripe Checkout commerce foundation for https://shop.zeaz.dev.

## Included
- Thai/English storefront backed by the live product catalog API.
- Product admin UI at /admin/; API requires X-Shop-Admin-Key.
- FastAPI + SQLAlchemy + PostgreSQL 17 + Alembic migrations.
- Stripe-hosted Checkout Sessions using server-side database prices and shipping/tax configuration.
- Required idempotency keys, inventory reservations, immutable order-item snapshots and signed Stripe webhook verification.
- Webhook event deduplication, payment/order reconciliation and inventory release for failed/expired sessions.
- Docker Compose isolates PostgreSQL on an internal data network, separates app ingress, and grants Stripe egress only to the API; only Nginx binds to loopback.
- Nginx checkout rate limiting and health checks.

## Run locally
```bash
cp .env.shop.example .env.shop
# Set independent secrets using openssl rand -hex 32 for POSTGRES_PASSWORD and SHOP_ADMIN_API_KEY.
docker compose --env-file .env.shop -f docker-compose.shop.yml config
docker compose --env-file .env.shop -f docker-compose.shop.yml up -d --build
```

Open http://127.0.0.1:8088 for the storefront and /admin/ for product operations. Protect admin paths with Cloudflare Access before public exposure.

## Stripe Test Mode
Checkout remains disabled by default. Before enabling it in a private Test Mode environment, configure:
- STRIPE_SECRET_KEY with a Stripe Test Mode secret
- STRIPE_WEBHOOK_SECRET=whsec_...
- STRIPE_MODE=test
- STRIPE_ALLOWED_SHIPPING_COUNTRIES with merchant-approved ISO country codes
- STRIPE_SHIPPING_RATE_IDS with configured Test Mode shr_... rates
- STRIPE_AUTOMATIC_TAX_ENABLED=true only after Stripe Tax registration/configuration
- all four checkout flags set to true

Webhook endpoint: /api/webhooks/stripe. Required events: Checkout completed, async payment succeeded/failed, and Checkout expired. Follow the deployment and Stripe operations guide. Never commit Stripe secrets.

## Hard launch gates
Live payment requires a verified merchant account, approved seller/product rights and commercial terms, shipping/tax configuration, privacy and retention approval, successful Test Mode E2E, webhook replay tests, backup/restore, monitoring, independent review and explicit production approval. Live mode additionally requires ALLOW_LIVE_PAYMENTS=true and COMMERCE_LAUNCH_APPROVED=true, plus a Live Mode secret.

Order listing, guarded processing/fulfillment transitions, carrier/tracking updates and order audit events are implemented on the commerce-operations branch. Stripe refund requests are implemented with durable idempotency, refundable-balance checks and refund webhook reconciliation. Disputes/chargebacks and automated payment reconciliation remain unimplemented. Fulfillment is blocked for orders flagged for payment/inventory review. Orders with payment/inventory mismatches are flagged for manual review; no automatic fulfillment occurs. This branch is not a production release and no production deployment has been performed.


### Refund operations

The admin endpoint `POST /api/admin/orders/{order_id}/refund` accepts an optional `amount_minor` and a Stripe-supported reason. It requires a unique `Idempotency-Key`, checks the remaining paid balance including pending refunds, stores the refund attempt before contacting Stripe, and uses a stable Stripe idempotency key. Ambiguous provider failures remain pending and flag the order for manual review. Stripe `refund.updated` and `refund.failed` webhook events update the durable refund record and cumulative refunded amount. Inventory is not automatically restocked after a refund; returned goods must be inspected and restocked through a separately controlled process.

Subscribe the Stripe webhook endpoint to `refund.updated` and `refund.failed` in addition to Checkout Session events. Refunds are real financial actions against the configured Stripe account; restrict the admin UI/API with Cloudflare Access and grant refund authority only to authorized operators. Refund execution has unit coverage but has not yet been verified against a real Stripe Test Mode account.
