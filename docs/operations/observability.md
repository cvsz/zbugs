# Observability

## Signals

- Structured application logs with correlation/request IDs.
- Metrics for request rate, error rate, latency, DB pool saturation, queue depth/age, job retries, webhook outcomes, payment reconciliation lag, inventory reservation conflicts, refunds, and shipment exceptions.
- Distributed traces across API, database, queue, and provider calls where feasible.
- Error reporting with PII/secret scrubbing.

## Alerts

Prioritize actionable alerts for elevated 5xx, checkout failures, webhook signature failures, payment/order reconciliation drift, stuck jobs, DB capacity, backup failures, and unusual refund/admin activity.

## Privacy

Never log passwords, session tokens, API keys, raw card data, full addresses, or complete provider webhook bodies. Redact identifiers where not operationally necessary and define retention/access controls.

## Operations

Every alert must have an owner, severity, runbook, and escalation path. Dashboard presence alone is not evidence that alert routing works; test alert delivery.
