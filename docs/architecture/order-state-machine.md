# Order, Payment, and Fulfillment State Machines

Keep order lifecycle, payment lifecycle, and fulfillment lifecycle separate. The following are proposed states; transitions must be implemented as explicit validated commands.

## Order states

- draft
- pending_payment
- confirmed
- preorder
- processing
- completed
- cancelled
- refund_pending
- partially_refunded
- refunded

## Payment states

- not_started
- requires_action
- pending
- authorized
- captured
- failed
- partially_refunded
- refunded
- disputed

## Fulfillment states

- unfulfilled
- on_hold
- allocated
- picking
- packed
- shipped
- delivered
- delivery_exception
- returned

## Invariants

- An order cannot become confirmed/paid from a client redirect alone.
- Captured payment amount must equal the reconciled amount expected for the order, accounting for explicitly supported adjustments.
- Total successful refunds cannot exceed captured amount.
- Duplicate provider events do not duplicate captures, refunds, shipments, or notifications.
- A shipment cannot be marked shipped without a carrier/provider shipment reference or an explicitly documented manual-fulfillment path.
- Inventory reservation and release are transactional and idempotent.
- Cancellation/refund transitions preserve financial and audit history.
- State transitions are enforced in the domain layer, not only in UI controls.

## Operational events

Record actor, timestamp, correlation ID, source, prior state, new state, and safe metadata for every transition. Avoid storing secrets or raw payment payloads in audit logs.
