# About zBugs

zBugs is a ZEAZDEV project to design and build an independent direct-to-consumer commerce platform for the Stompy Bugs product concept.

## Mission

Deliver a secure, maintainable commerce system spanning storefront, cart, checkout, orders, preorders, payments, fulfillment, customer support, and administration—without requiring Shopify as a runtime dependency.

## Project principles

- Security and privacy by design.
- Evidence-based product and commercial claims.
- No live transactions until seller authority and operational prerequisites are verified.
- Modular monolith first; avoid premature microservices.
- Idempotent payment/refund/webhook processing.
- Strict inventory reservation and oversell prevention.
- Separate payment and fulfillment state machines.
- Auditable administrative actions and least-privilege access.
- Reproducible tests, deployment, backup, restore, and rollback.

## Maintainer

- Repository owner: [cvsz](https://github.com/cvsz)
- Independent reviewer: [policedbc](https://github.com/policedbc) (review role; not a repository owner)

## Non-goals

- Copying Shopify or another vendor's proprietary implementation.
- Reusing third-party branding, product photography, video, or marketing copy without permission.
- Inventing product specifications, reviews, price, stock, certifications, or shipping promises.
- Activating payment capture or production customer data before the required legal, security, and operational gates pass.

## Current status

Documentation and requirements foundation. No production storefront, payment integration, fulfillment integration, or deployment is verified.
