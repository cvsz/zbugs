# System Architecture

## Decision

Start with a modular monolith. A single deployable API and worker process can contain bounded modules while preserving clear interfaces. Split services only when measured scaling, isolation, or team ownership justifies the operational cost.

## Proposed components

- Storefront: Next.js + TypeScript; mobile-first public catalog and customer flows.
- Admin: Next.js + TypeScript; privileged operations with server-side RBAC.
- API: FastAPI + Pydantic; REST/OpenAPI boundary and business orchestration.
- Database: PostgreSQL; SQLAlchemy and Alembic migrations.
- Queue/cache: Redis; asynchronous notifications, webhook follow-up, and background work.
- Worker: Python process consuming durable jobs with retries and dead-letter handling.
- Media: S3-compatible object storage with private-by-default uploads and controlled public delivery.
- Edge: Cloudflare DNS/CDN/WAF/TLS under the designated ZEAZDEV infrastructure owner.
- Runtime: Docker Compose for initial development/deployment; evaluate Kubernetes only with operational justification.
- Observability: structured logs, metrics, traces, alerting, and error reporting.

## Bounded modules

Catalog, pricing, inventory, cart, checkout, customers, orders, payments, refunds, fulfillment, shipping, support, identity/access, audit, notifications, and reporting.

Modules own their domain logic and expose application interfaces. Avoid cross-module direct database writes.

## Trust boundaries

1. Browser to edge/API: untrusted input, rate limiting, CSRF/CORS controls, schema validation.
2. API to database: least-privilege service identity, parameterized queries, transaction boundaries.
3. API to payment provider: outbound allowlisted HTTPS, timeouts, idempotency, response validation.
4. Payment provider to webhook: raw-body signature verification, timestamp/replay controls, event deduplication.
5. Admin user to privileged APIs: MFA, RBAC, object-level authorization, audit.
6. Worker to queue/providers: scoped credentials, bounded retries, idempotent handlers.

## Data and money

Use UUID primary identifiers where useful. Use integer minor units or NUMERIC for money; never float. Persist currency explicitly. Store timestamps in UTC. Order items capture immutable product title, SKU, unit price, currency, and relevant tax/discount snapshots.

## Deployment posture

No production topology, domains, secrets, or cloud accounts are assumed. Keep shared DNS/tunnel ownership in the designated infrastructure repository. Require health/readiness checks, migrations with rollback strategy, encrypted backups, restore drills, and deployment evidence before production claims.
