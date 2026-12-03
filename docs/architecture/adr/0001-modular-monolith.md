# ADR 0001: Start with a Modular Monolith

- Status: Proposed
- Date: 2026-12-03

## Context

The initial product scope spans catalog, cart, checkout, orders, payments, inventory, fulfillment, support, and administration. Early microservices would introduce distributed transactions, network failure modes, deployment complexity, and duplicated operational controls before scale or team boundaries are known.

## Decision

Start with a modular monolith and a separate background worker process. Establish bounded domain modules, explicit application interfaces, and independent payment/fulfillment state machines. Use PostgreSQL transactions for core invariants and Redis only for cache/queue concerns that justify it.

## Consequences

Positive:
- Lower initial operational complexity and cost.
- Easier transactional consistency for order/inventory workflows.
- Faster integration and end-to-end testing.

Trade-offs:
- Requires discipline to prevent module coupling.
- Scaling components independently is limited until extraction.
- A single deployable API has a broader failure domain.

## Revisit when

Measured load, deployment isolation, team ownership, security boundaries, or provider integration constraints demonstrate a clear benefit to service extraction.
