# Storefront UX Specification

## Routes

- `/` home
- `/products/stompy-bugs` product detail
- `/cart`
- `/checkout`
- `/checkout/success`
- `/track-order`
- `/account`
- `/account/orders`
- `/faq`
- `/shipping`
- `/returns`
- `/contact`
- `/privacy`
- `/terms`

## Home page

Hero with approved product media and a clear CTA; product benefits; how it works; verified specifications; authorized demonstration media; verified reviews only; price/availability; shipping/returns summary; FAQ; safety and trust information.

## Product page

Show verified title, description, media, variants, price/currency, stock or preorder status, shipping eligibility, product dimensions/specifications, instructions, warnings, and policy links. Hide unknown fields rather than inventing values.

## Cart and checkout

Cart totals are server-authoritative. Checkout collects only necessary contact and delivery data, validates destination eligibility, presents all charges before payment, and provides accessible error recovery. Use a provider-hosted/tokenized payment flow; never collect raw card data directly.

## Visual direction

Proposed visual language: playful, friendly, colorful; green/orange/purple accents, warm neutral backgrounds, rounded typography, clear contrast, large touch targets, and responsive layouts. Do not reproduce the reference brand's protected trade dress or assets without permission. Any generated concept art must be labelled as illustrative and not actual product photography.

## Accessibility and performance

Target WCAG 2.2 AA where applicable; keyboard navigation, visible focus, semantic landmarks, accessible validation, reduced-motion support, optimized media, responsive images, and defined Core Web Vitals budgets.
