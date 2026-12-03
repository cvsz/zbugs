# ZEAZ Shop Runtime

A demo-first storefront and catalog API intended for `Shop.zeaz.dev`.

## Scope

- Thai/English storefront preview.
- Product information is limited to facts already documented in the repository.
- Catalog API exposes an explicit `demo_catalog` mode.
- Local interest list only; it is not an order and is not persisted.
- No checkout, payment capture, order creation, accounts, or customer personal-data collection.
- Nginx reverse proxy and FastAPI API run on a private Docker network.

## Run

From the repository root:

```bash
cp .env.shop.example .env.shop
docker compose --env-file .env.shop -f docker-compose.shop.yml config
docker compose --env-file .env.shop -f docker-compose.shop.yml up -d --build
```

Open `http://127.0.0.1:8088`. See [Shop.zeaz.dev deployment](../docs/operations/shop-zeaz-dev.md) before connecting the Cloudflare Tunnel.

## Test API

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r shop/backend/requirements-dev.txt
PYTHONPATH=shop/backend pytest -q shop/backend/tests
```

This is a deployment foundation, not a production commerce system.
