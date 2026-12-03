# zBugs — Stompy Bugs Commerce Platform

An independent, security-first commerce platform for the Stompy Bugs product concept. This repository captures the product requirements, commerce rules, architecture, security controls, and delivery plan discussed for ZEAZDEV.

> **Current state: demo application foundation.** A minimal Next.js storefront and FastAPI read-only catalog/health API now exist on a feature branch. This is not a complete commerce platform or production deployment. Real commerce remains disabled until seller authority, product rights, pricing, payment eligibility, shipping, inventory, and applicable product-safety requirements are verified.

## Product scope

Build an independent D2C commerce experience covering product discovery, cart, checkout, customer orders, preorder handling, payment reconciliation, shipping/tracking, refunds, support, and an administrative console.

The reference product page and shipping page are research inputs only:

- Product reference: https://d95wfm-wt.myshopify.com/products/stompy-bugs
- Shipping reference: https://d95wfm-wt.myshopify.com/pages/stompy-bugs-shipping

The implementation must not depend on Shopify at runtime. Reproduce only the general customer journey and required functionality. Do not copy proprietary source code, brand assets, photos, video, or marketing copy without documented permission.

## Architecture direction

- Modular monolith initially; split services only when justified by measured operational needs.
- Storefront/admin: Next.js, TypeScript, Tailwind CSS.
- API: FastAPI, Pydantic, OpenAPI.
- Persistence: PostgreSQL, SQLAlchemy, Alembic.
- Cache/work queue: Redis and Python workers.
- Media: S3-compatible object storage.
- Runtime: Docker Compose initially; Kubernetes only when justified.
- Edge: Cloudflare for DNS/CDN/WAF/TLS under the designated infrastructure owner's control.
- Quality: Pytest, Playwright, GitHub Actions, CodeQL, dependency review.

Implemented in the current demo branch: Next.js storefront, FastAPI health/catalog API, SQLAlchemy data models, an Alembic initial migration, and a loopback-only Docker Compose stack with PostgreSQL and Redis. The API currently checks database/Redis readiness; catalog responses remain static and non-purchasable. An atomic stock/preorder reservation service is implemented at the domain layer but is not exposed through an order API. Authentication, admin, cart, checkout, payment/webhook processing, refunds, fulfillment workflows, background jobs, and production operations remain unimplemented.

## Repository map

- [Product requirements](docs/product/requirements.md)
- [Commerce rules](docs/business/commerce-rules.md)
- [System architecture](docs/architecture/system-architecture.md)
- [Order state machine](docs/architecture/order-state-machine.md)
- [Storefront UX specification](docs/ux/storefront-spec.md)
- [Data model](docs/database/data-model.md)
- [Security threat model](docs/security/threat-model.md)
- [Implementation roadmap](docs/roadmap/implementation-plan.md)
- [Acceptance criteria](docs/verification/acceptance-criteria.md)
- [Implementation checklist](IMPLEMENTATION-CHECKLIST.md)
- [Security policy](SECURITY.md)

## Verified facts, assumptions, and unknowns

Known from the reference material reviewed so far: the concept is an interactive floor projector game in which projected bugs/objects are stomped during indoor play. The details must be revalidated against current authorized product materials before becoming customer-facing claims.

Unknown and must not be fabricated: seller legal identity and jurisdiction, authorization to sell the product, product specifications and safety certifications, price, SKU, available inventory, preorder capacity, payment provider eligibility, payout account, shipping origin/carrier/countries/rates, tax obligations, warranty, and final return/refund terms.

## Safety gates

- Demo/catalog mode only until all commercial facts are verified.
- No live payment capture, real orders, or customer PII collection during the demo phase.
- Payment redirects are never proof of payment; verify signed webhooks or server-to-server provider status.
- Never store raw card data.
- Enforce server-side authorization, tenant/object ownership, webhook idempotency, inventory concurrency controls, and immutable order-item snapshots.
- Keep payment state separate from fulfillment state.
- Do not claim production readiness from documentation or green template CI alone.

## Demo application

See [demo runtime instructions](docs/operations/demo-runtime.md) for local startup. The demo listing is intentionally non-purchasable and exposes no customer-data or payment endpoints. Application foundation details and verification gaps are tracked in [application foundation verification](docs/verification/application-foundation.md).

## Getting started

1. Read [AGENTS.md](AGENTS.md), [SECURITY.md](SECURITY.md), and [CONTRIBUTING.md](CONTRIBUTING.md).
2. Review the discovery and architecture documents under `docs/`.
3. Resolve the unknowns in the requirements document before enabling checkout.
4. Implement the smallest vertical slice with tests and security controls.
5. Use feature branches and pull requests. Independent review by `policedbc` is required; `cvsz` performs authorized merge actions only after all required checks and governance gates pass.

## Status vocabulary

- **Proposed**: design or plan only.
- **Partial**: some implementation exists; remaining scope is explicit.
- **Verified**: supported by reproducible evidence on the exact commit/environment.
- **Blocked**: cannot safely proceed because a prerequisite or authorization is missing.

## License

See [LICENSE](LICENSE). Confirm commercial rights and third-party asset licenses separately before launch.
