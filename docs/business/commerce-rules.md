# Commerce Rules

## Catalog and pricing
- Catalog content is published only after product facts and media rights are approved.
- Prices are calculated server-side and stored in integer minor units with ISO 4217 currency.
- Never trust client-submitted unit price, discount, shipping fee, tax, or total.
- Promotions require explicit validity windows, usage limits, and stacking rules.

## Cart and checkout
- Revalidate product status, quantity, price, shipping destination, and availability at checkout.
- Use a checkout-session expiry and idempotency key.
- Do not create a paid order from a browser redirect or client callback.
- Customer order lookup must require authenticated ownership or a high-entropy, scoped token; avoid enumerable IDs and IDOR.

## Inventory and preorder
- Inventory availability is computed transactionally: on-hand minus reserved and allocated quantities.
- Reserve inventory with row-level locking or an atomic conditional update.
- Reservations expire and are released idempotently when payment fails or checkout expires.
- Preorder capacity is an explicit admin-controlled limit, not an assumed quantity.
- Do not display stock or delivery estimates unless backed by current operational data.

## Payments
- Provider integration is abstracted behind an adapter.
- Verify webhook signature against the raw request body and provider secret.
- Deduplicate provider event IDs and make processing idempotent.
- Reconcile payment status server-to-server.
- Store provider references and safe metadata only; never store PAN/CVV.
- Refund amount must not exceed captured amount; partial refunds require explicit policy and admin authorization.

## Fulfillment and refunds
- Payment state and fulfillment state are separate.
- A paid order is not necessarily ready to ship.
- Shipment creation requires an eligible fulfillment state and validated address.
- Preserve tracking history and provider/carrier event identifiers.
- Pre-shipment full refund promise from reference materials is unverified; implement only after seller policy approval.
- Post-shipment returns/refunds follow the final published policy and applicable consumer law.

## Administration
- Enforce RBAC and object-level authorization server-side.
- Require MFA for privileged accounts.
- Log sensitive actions: price changes, inventory adjustments, refunds, order edits, staff/role changes, and settings changes.
- No silent edits to financial or order history; use adjustment/event records.
