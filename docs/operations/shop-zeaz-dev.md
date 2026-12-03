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

## Commerce safety

Checkout, order creation, payment capture and customer-data collection remain disabled. Order/order-item database foundations include product snapshots, but no public order endpoint or payment adapter exists. Do not enable flags manually. A real provider adapter, signed webhook verification, idempotency/replay controls, reconciliation/refunds, shipping and tax rules, privacy notice/legal basis, retention controls and E2E tests must be implemented and reviewed before launch.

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
| DB-backed catalog + admin API/UI | Implemented in PR; CI pending |
| PostgreSQL + Alembic migration | Implemented in PR; restore drill pending |
| Storefront reads catalog API | Implemented in PR; browser E2E pending |
| Cloudflare Tunnel / DNS / TLS | Not configured or verified |
| Cloudflare Access admin policy | Documented; not configured or verified |
| Seller/product facts and rights | Blocked on business evidence |
| Payment provider + checkout | Not implemented; disabled |
| Tax, shipping, returns, warranty, privacy | Blocked on business decisions/review |
| Production deployment | Not performed |
