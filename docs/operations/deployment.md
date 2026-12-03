# Deployment

## Current status

No deployment target, production domain, account, secret store, or live environment is selected or verified. Do not create DNS records or shared tunnel routes from this repository; use the designated infrastructure owner.

## Proposed initial topology

Docker Compose for local development and a controlled single-host pilot:
- storefront/admin web runtime
- FastAPI API
- worker
- PostgreSQL
- Redis
- S3-compatible media storage (external or self-hosted after threat/capacity review)
- reverse proxy/edge owned by infrastructure repository

Production deployment requires explicit environment separation, pinned images/dependencies, non-root containers, read-only filesystems where practical, resource limits, network segmentation, health/readiness checks, TLS, and secret injection outside source control.

## Release sequence

1. Build immutable artifacts from a reviewed commit.
2. Run unit, integration, E2E, SAST, dependency, container, and secret checks.
3. Apply backward-compatible database migrations.
4. Deploy to staging and verify health, checkout-disabled mode, and critical flows.
5. Obtain required approval before production rollout.
6. Monitor errors, latency, queues, database health, and provider reconciliation.
7. Keep a tested rollback path; do not roll back migrations destructively.

## Readiness evidence

Record exact commit SHA, artifact digest, environment, migration version, smoke-test results, approver, deployment timestamp, and rollback target. A successful build is not deployment verification.
