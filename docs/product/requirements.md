# Product Requirements

## Product concept

The reference describes an interactive floor-projection game: colorful bug/garden-like objects are projected onto a floor and players interact by stomping them. Indoor, dim-room use is suggested by the reference material. All product claims must be rechecked against current authorized materials before publication.

Reference URLs:
- https://d95wfm-wt.myshopify.com/products/stompy-bugs
- https://d95wfm-wt.myshopify.com/pages/stompy-bugs-shipping

## Functional scope

1. Product detail page with verified description, media rights, price, availability, shipping summary, and FAQs.
2. Cart with server-calculated prices and validated quantities.
3. Checkout session with validated customer/address data and shipping eligibility.
4. Payment provider adapter with signed webhook verification and idempotency.
5. Customer order confirmation and secure order lookup.
6. Preorder/inventory allocation with explicit capacity and no overselling.
7. Shipment creation, tracking events, delivery exceptions, and customer notifications.
8. Refund/return workflow with authorization and audit history.
9. Admin console for catalog, pricing, inventory, orders, refunds, shipments, support, staff roles, and audit logs.

## Non-functional requirements

- Server-side authorization on every protected resource.
- No raw payment-card storage.
- Monetary values use integer minor units or exact decimal types, never binary floating point.
- UTC timestamps and ISO 4217 currency codes.
- Webhook and refund operations are idempotent.
- Order items retain immutable product/price snapshots.
- Structured logs redact credentials, payment data, and unnecessary PII.
- Database backups are encrypted and restore-tested.
- Accessibility and mobile-first UX are part of acceptance.

## Commercial launch blockers

Do not enable real checkout until each is verified:
- Seller legal entity, jurisdiction, authority to sell, and product IP/license rights.
- Final product specifications, instructions, warnings, age guidance, and applicable safety/compliance evidence.
- Approved product name/branding and licensed media.
- Price, currency, taxes, SKU/variants, inventory, and preorder capacity.
- Payment provider onboarding, merchant eligibility, fees, settlement, refunds, and webhook contract.
- Shipping origin, supported destinations, carrier/service, rates, tracking, delivery estimates, customs/duties, and return address.
- Final cancellation, refund, warranty, privacy, and terms policies.

## Unknowns register

All items above remain **Unknown** until evidence is attached to a decision record or approved source document. Do not infer from competitor/reference page wording.
