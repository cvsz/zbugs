# ZEAZ Shop

Storefront and commerce foundation for `https://shop.zeaz.dev`.

## Included
- Thai/English storefront reads published products from the API.
- Product admin UI at `/admin/`; API requires `X-Shop-Admin-Key`.
- FastAPI + SQLAlchemy + PostgreSQL 17 + Alembic migrations.
- Stripe selected as payment provider; pinned Stripe Python SDK and test-mode configuration are included.
- Docker Compose private database/API network; only Nginx binds to loopback.
- Health endpoints and CI migration/build/container smoke tests.

## Run locally
```bash
cp .env.shop.example .env.shop
# Set independent secrets using `openssl rand -hex 32` for POSTGRES_PASSWORD and SHOP_ADMIN_API_KEY.
docker compose --env-file .env.shop -f docker-compose.shop.yml config
docker compose --env-file .env.shop -f docker-compose.shop.yml up -d --build
```
Open `http://127.0.0.1:8088` for the storefront and `/admin/` for product operations. Protect admin paths with Cloudflare Access before public exposure.

The catalog starts empty. Add verified product facts through admin, then publish only after commercial/legal checks. Prices are integer minor units.

## Hard launch gates
Checkout, order creation, payment capture and customer personal-data collection remain disabled. Stripe checkout sessions, signed webhook handling, inventory reservation, refund/reconciliation, tax/shipping, customer accounts and fulfillment are not implemented. Order tables are foundations only. Do not enable checkout by changing environment variables.

See [deployment and operations](../docs/operations/shop-zeaz-dev.md). This is not a production release until CI, independent review, domain routing, access policy, business evidence, payment and privacy gates are verified.
