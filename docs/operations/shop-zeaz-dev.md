# Shop.zeaz.dev Deployment Foundation

## Current release mode

The initial storefront is a **demo catalog only**. It has no database, authentication, customer accounts, order creation, payment provider, fulfillment integration, or customer-data collection. Product price, inventory, specifications, seller authority, product rights, and shipping terms are deliberately not fabricated. Do not enable checkout until the commercial and security launch gates are approved.

## Runtime topology

```text
Browser
  -> Cloudflare DNS / TLS / WAF
  -> Cloudflare Tunnel (outbound connection)
  -> http://127.0.0.1:8088 (Nginx storefront)
       -> /api/* reverse proxy
       -> api:8000 (FastAPI, private Docker network)
```

Only the Nginx port is published, bound to loopback. The FastAPI service is reachable only on the internal Docker network. Do not publish port 8000 to the host or internet.

## Prerequisites

- Docker Engine and Docker Compose v2.
- An existing Cloudflare Tunnel owned by the ZEAZDEV infrastructure account.
- Authorization to add the `Shop.zeaz.dev` hostname to that tunnel.
- A host with sufficient disk space, monitoring and backup capacity.

## Configure and start

```bash
cp .env.shop.example .env.shop
# Review .env.shop; keep every commerce safety flag false.
docker compose --env-file .env.shop -f docker-compose.shop.yml config
docker compose --env-file .env.shop -f docker-compose.shop.yml build
docker compose --env-file .env.shop -f docker-compose.shop.yml up -d
docker compose --env-file .env.shop -f docker-compose.shop.yml ps
curl --fail http://127.0.0.1:8088/healthz
curl --fail http://127.0.0.1:8088/api/healthz
curl --fail http://127.0.0.1:8088/api/catalog
```

Expected API mode: `demo_catalog`; `checkout_enabled` and `customer_data_collection_enabled` must both be `false`.

## Cloudflare Tunnel route

Add this hostname to the existing tunnel in Cloudflare Zero Trust:

- Public hostname: `Shop.zeaz.dev`
- Service type: HTTP
- Service URL: `http://localhost:8088`
- Path: leave empty

If the tunnel is managed by a local ingress configuration, add the hostname rule before the existing catch-all rule and preserve every sibling route. Do not create a second tunnel or replace shared DNS records. Let Cloudflare manage the tunnel DNS target; do not point the hostname directly at the origin IP. Verify that the Cloudflare certificate is active and that the origin remains loopback-only. Configure rate limiting at the Cloudflare edge (for example, an API path rule) rather than by Nginx source IP: requests arriving through a local Cloudflare Tunnel can share the same origin-side source address.

## Production hardening still required

- Pin container images by digest and generate an SBOM/provenance record.
- Add PostgreSQL schema/migrations, encrypted backups, restore drills and documented RPO/RTO before persistent commerce data exists.
- Add authentication, MFA, RBAC and object-level authorization before admin or customer accounts.
- Add privacy notice, consent/legal basis, retention/deletion workflow and PII-safe logs before collecting personal data.
- Select an eligible payment provider; implement signed webhook verification, idempotency, replay protection, reconciliation and refund controls.
- Implement inventory reservation/expiry and concurrency tests before accepting orders.
- Verify seller legal identity, authority to sell, product IP/media rights, product safety/compliance, SKU, price/currency, stock/preorder cap, tax, shipping origin/rates, warranty and return policy.
- Add staging, CI deployment approvals, monitoring/alerts, incident response, backup/restore and rollback drills.
- Configure HSTS only after the production HTTPS path has been verified end to end.

## Operational commands

```bash
docker compose --env-file .env.shop -f docker-compose.shop.yml logs --tail=100 -f
docker compose --env-file .env.shop -f docker-compose.shop.yml restart
docker compose --env-file .env.shop -f docker-compose.shop.yml down
```

`down` stops and removes the demo containers/network. It does not remove persistent volumes because this demo stack defines none.

## Release gates

| Gate | Initial state | Evidence required |
| --- | --- | --- |
| Demo storefront build | Pending | Docker build and smoke tests |
| Local API health | Pending | `/api/healthz` response |
| Domain routing | Blocked | Cloudflare Tunnel hostname verification |
| Seller/product authority | Blocked | Written authorization and verified product facts |
| Payment and refunds | Not implemented | Provider eligibility, signed webhooks, reconciliation tests |
| Customer data/privacy | Disabled | Legal/privacy review, data map and retention controls |
| Inventory/fulfillment | Not implemented | Concurrency, reservation and shipping tests |
| Production readiness | Blocked | All applicable security, operational and business gates verified |
