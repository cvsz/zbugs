# Application Foundation Verification

## Implemented in this increment

- FastAPI liveness/readiness endpoints.
- Read-only demo catalog endpoint with null price and `purchasable=false`.
- Next.js demo storefront and product placeholder.
- Loopback-only Docker Compose ports.
- Non-root runtime users and basic container hardening.
- SQLAlchemy models and Alembic migrations for catalog, orders, order-item snapshots, inventory, payments, refunds, webhooks, shipments, and audit events.
- Conditional-update inventory/preorder reservation service with unit coverage.
- PostgreSQL migration upgrade/downgrade/upgrade CI job.
- Application CI workflow for API tests and frontend production build.

## Not implemented

- Database integration or migrations.
- Authentication, sessions, customer records, admin, cart, checkout, payment/webhook processing, refunds, shipping workflows, and order APIs.
- Production secrets, object storage, telemetry, backup/restore, deployment, or public ingress.

## Required local verification

```bash
cd apps/api
python -m pip install -e ".[dev]"
ruff check app tests
pytest
cd ../storefront
npm install
npm run build
cd ../../
docker compose config
docker compose up --build
```

Record command output and exact commit SHA before marking these checks verified. CI results apply only to the exact commit reported by GitHub.
