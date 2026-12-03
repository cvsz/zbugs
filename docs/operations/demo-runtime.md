# Demo Runtime

## Scope

The current application scaffold is local demo only. The API exposes health endpoints and a non-purchasable placeholder catalog item. The storefront contains no checkout, customer account, analytics, tracking, payment, or PII collection flow.

## Local prerequisites

- Docker Engine and Docker Compose plugin
- Available loopback ports 3000 and 8000

Start:

```bash
docker compose up --build
```

Verify:

```bash
curl --fail http://127.0.0.1:8000/health/live
curl --fail http://127.0.0.1:8000/health/ready
curl --fail http://127.0.0.1:8000/api/v1/products
```

Open http://127.0.0.1:3000. API documentation is at http://127.0.0.1:8000/api/docs.

Stop:

```bash
docker compose down
```

No persistent volumes or real customer records are configured. Do not expose these development ports to a public interface. This compose file is not a production deployment specification.

## Production blockers

Before a production design is approved, add managed secrets, TLS termination, network segmentation, durable PostgreSQL/Redis services, migrations, encrypted backups, restore drills, monitoring, alerting, hardened image pinning, vulnerability scanning, deployment approvals, and tested rollback procedures.
