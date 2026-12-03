# Demo Runtime

## Scope

This is a local demo environment, not a production deployment. It contains a Next.js storefront, FastAPI API, PostgreSQL database, Redis service, and an Alembic migration job. The catalog remains a static, non-purchasable placeholder. No checkout, customer accounts, payment capture, or PII collection exists.

## Prerequisites

- Docker Engine and Docker Compose plugin
- Available loopback ports 3000 and 8000

## Start

```bash
docker compose up --build
```

Compose starts PostgreSQL and Redis, waits for their health checks, applies Alembic migrations, then starts the API and storefront. Demo database credentials are intentionally hard-coded for local use only and MUST be replaced with managed secrets before any shared environment.

## Verify

```bash
curl --fail http://127.0.0.1:8000/health/live
curl --fail http://127.0.0.1:8000/health/ready
curl --fail http://127.0.0.1:8000/api/v1/products
```

Open http://127.0.0.1:3000. API documentation is at http://127.0.0.1:8000/api/docs.

## Database migrations

The migration service runs `alembic upgrade head` before the API starts. For a manual migration from the API image/container:

```bash
alembic current
alembic history
```

Review migration scripts before applying them to any persistent or production database. Back up the database before production migrations.

## Stop

```bash
docker compose down
```

This preserves named demo volumes. To intentionally delete local demo database/cache data, use `docker compose down -v`; this is destructive and should not be used against shared environments.

## Production blockers

Before production approval, replace demo credentials with a secrets manager, enforce TLS, isolate networks, pin images by digest, add durable managed PostgreSQL/Redis, define retention and encrypted backup policies, test restore and disaster recovery, add monitoring/alerting, scan images and dependencies, and implement approved deployment/rollback procedures. Add authentication, RBAC, customer/order workflows, payment-provider verification, inventory concurrency controls, and complete security tests before enabling commerce.
