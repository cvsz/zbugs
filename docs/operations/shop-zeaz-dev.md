# Shop.zeaz.dev Deployment and Operations

## Architecture

```text
Internet -> Cloudflare DNS/TLS/WAF/Access -> existing Tunnel
  -> http://127.0.0.1:8088 (Nginx storefront + /admin)
       -> /api/* -> FastAPI -> PostgreSQL 17 (private Docker network)
```

Only Nginx is published and binds to loopback. PostgreSQL and FastAPI have no host-published ports. The browser catalog is database-backed; admin product UI is at `/admin/`.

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

## Stripe payment provider

Stripe is the selected provider. The Stripe Python SDK is included in the backend runtime, and Compose passes the server-side configuration to the API container. The integration remains fail-closed: checkout, order creation, capture and customer-data collection are forced off in Compose.

1. Create/verify the ZEAZDEV business account in Stripe Thailand and complete Stripe's business verification.
2. Use Stripe test mode first. Put only the test secret key in `STRIPE_SECRET_KEY`; keep the webhook signing secret in `STRIPE_WEBHOOK_SECRET`. Never place secret keys in frontend assets, Git, issue comments, or chat.
3. Keep `STRIPE_MODE=test`. Do not enable live keys or checkout until the order lifecycle, signed webhook, idempotency, refund/reconciliation, tax/shipping, privacy and E2E gates are complete.
4. The planned hosted payment flow uses Stripe Checkout Sessions. The backend must derive line items and amounts from locked database product snapshots, not client-supplied prices. Use idempotency keys for session creation.
5. Webhooks must verify the Stripe signature against the unmodified raw request body. Persist Stripe event IDs under a unique constraint and process duplicate/retried deliveries idempotently. Only verified successful payment events may transition an order to paid; the success redirect is not proof of payment.
6. Subscribe only to required events, including `checkout.session.completed`, `checkout.session.async_payment_succeeded` and `checkout.session.async_payment_failed`. Implement refund/dispute handling before fulfillment is enabled.

Stripe supports Thai businesses. Thailand accounts can accept payments in multiple currencies but payouts settle in THB. Stripe's Thailand payment-method guidance lists Visa/Mastercard, eligible debit cards, Google Pay/Apple Pay subject to local availability, and PromptPay in THB; exact availability depends on account and transaction eligibility. Do not hardcode `payment_method_types`; Stripe's dynamic payment methods should determine eligible methods.

Official references:
- [Stripe Checkout Sessions and fulfillment](https://docs.stripe.com/payments/checkout)
- [Stripe webhook signature verification](https://docs.stripe.com/webhooks)
- [Stripe global availability](https://stripe.com/global)
- [Thailand supported payment methods and currencies](https://support.stripe.com/questions/supported-payment-methods-currencies-and-businesses-for-stripe-accounts-in-thailand?locale=en-GB)
- [Thailand account verification requirements](https://support.stripe.com/questions/what-information-is-required-to-open-a-stripe-account-in-thailand?locale=en-GB)

## Commerce safety

The Stripe provider selection and SDK dependency are in place, but a payment adapter, public checkout/order endpoint, signed webhook handler, inventory reservation, refund/reconciliation and fulfillment workflow are not implemented yet. Do not enable flags manually. Seller authority, product rights, product facts, tax/shipping rules, privacy notice/legal basis and retention controls must be verified before collecting customer data or accepting orders.

## Cloudflare Tunnel

Add a published application route to the existing tunnel:
- Hostname: `shop.zeaz.dev`
- Service: HTTP
- URL: `http://localhost:8088`

Cloudflare maps the public hostname to a local service and creates the tunnel DNS record when adding the dashboard route. Preserve sibling hostnames and keep catch-all last for locally managed ingress. Configure edge rate limits for public API paths and Access for admin paths. Do not expose the origin IP or open port 8088 to LAN/WAN.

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
| DB-backed catalog + admin API/UI | Implemented in PR; CI remediation in progress |
| PostgreSQL + Alembic migration | Implemented in PR; restore drill pending |
| Storefront reads catalog API | Implemented in PR; browser E2E pending |
| Stripe provider selection + SDK | Implemented; payment adapter pending |
| Stripe checkout + signed webhooks | Not implemented; disabled |
| Cloudflare Tunnel / DNS / TLS | Not configured or verified |
| Cloudflare Access admin policy | Documented; not configured or verified |
| Seller/product facts and rights | Blocked on business evidence |
| Tax, shipping, returns, warranty, privacy | Blocked on business decisions/review |
| Production deployment | Not performed |
