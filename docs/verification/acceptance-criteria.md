# Acceptance Criteria

## Product and legal
- [ ] Seller identity, authority to sell, and product/media rights are documented.
- [ ] Customer-facing product specifications and safety statements are evidence-backed.
- [ ] Price, currency, SKU, inventory/preorder limits, shipping, tax, returns, and privacy terms are approved.

## Storefront and commerce
- [ ] Mobile-first product journey works with keyboard and screen-reader support.
- [ ] Client cannot alter authoritative prices, shipping, tax, discounts, or totals.
- [ ] Checkout validates destination and product availability.
- [ ] Order lookup cannot disclose another customer's order.
- [ ] Inventory concurrency tests demonstrate no overselling.
- [ ] Payment redirect cannot mark an order paid.
- [ ] Invalid, duplicate, replayed, and out-of-order webhooks are safely handled.
- [ ] Refunds cannot exceed captured funds and are idempotent.
- [ ] Payment and fulfillment states remain independent.

## Security and operations
- [ ] Admin MFA, RBAC, object authorization, and audit logging are tested.
- [ ] No raw card data, credentials, or unnecessary PII are stored/logged.
- [ ] Dependency, secret, SAST, and container/IaC scans are enabled as applicable.
- [ ] Health/readiness, structured logs, metrics, and alerting are operational.
- [ ] Encrypted backup and isolated restore drill pass.
- [ ] Rollback procedure is tested in a production-equivalent environment.
- [ ] Required checks pass on the exact proposed release SHA.
- [ ] Independent reviewer approval is recorded for the exact PR head.

## Performance
- [ ] Define a reproducible load profile and environment before measuring.
- [ ] Initial target: p95 read API latency below 500 ms under the agreed baseline load, excluding external provider latency.
- [ ] No performance claim is made without a recorded test report and commit/environment identifiers.

A checked box requires attached evidence; documentation alone does not satisfy runtime criteria.
