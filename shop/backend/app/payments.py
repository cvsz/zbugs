from __future__ import annotations

import os
import re
import time
from urllib.parse import urlparse

import stripe


def _csv(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


def checkout_configuration_error() -> str | None:
    if os.getenv("CHECKOUT_ENABLED", "false").lower() != "true":
        return "checkout_disabled"
    if os.getenv("PAYMENT_PROVIDER", "disabled").lower() != "stripe":
        return "stripe_not_selected"
    if os.getenv("ORDER_CREATION_ENABLED", "false").lower() != "true":
        return "order_creation_disabled"
    if os.getenv("PAYMENT_CAPTURE_ENABLED", "false").lower() != "true":
        return "payment_capture_disabled"
    if os.getenv("CUSTOMER_DATA_COLLECTION_ENABLED", "false").lower() != "true":
        return "customer_data_collection_disabled"

    mode = os.getenv("STRIPE_MODE", "test").lower()
    configured_value = os.getenv("STRIPE_SECRET_KEY", "")
    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    if not configured_value or not webhook_secret:
        return "stripe_credentials_missing"
    if not webhook_secret.startswith("whsec_"):
        return "invalid_stripe_webhook_secret"
    if mode == "test" and not configured_value.startswith(("sk_" + "test_")):
        return "stripe_test_key_required"
    if mode == "live":
        if not configured_value.startswith(("sk_" + "live_")):
            return "stripe_live_key_required"
        if os.getenv("ALLOW_LIVE_PAYMENTS", "false").lower() != "true":
            return "live_payments_not_authorized"
        if os.getenv("COMMERCE_LAUNCH_APPROVED", "false").lower() != "true":
            return "commerce_launch_not_approved"
    elif mode != "test":
        return "invalid_stripe_mode"

    origin = os.getenv("SHOP_PUBLIC_ORIGIN", "")
    parsed = urlparse(origin)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return "https_public_origin_required"
    countries = _csv("STRIPE_ALLOWED_SHIPPING_COUNTRIES")
    if not countries:
        return "shipping_countries_not_configured"
    if any(not re.fullmatch(r"[A-Z]{2}", country) for country in countries):
        return "invalid_shipping_country_code"
    rates = _csv("STRIPE_SHIPPING_RATE_IDS")
    if not rates or any(not rate.startswith("shr_") for rate in rates):
        return "stripe_shipping_rates_not_configured"
    if os.getenv("STRIPE_AUTOMATIC_TAX_ENABLED", "false").lower() != "true":
        return "stripe_automatic_tax_not_enabled"
    return None


def checkout_is_enabled() -> bool:
    return checkout_configuration_error() is None


def stripe_client_key() -> str:
    if not checkout_is_enabled():
        raise RuntimeError("Stripe checkout is not configured")
    return os.environ["STRIPE_SECRET_KEY"]


def _stripe_request_options(idempotency_key: str) -> dict:
    return {"api_key": stripe_client_key(), "idempotency_key": idempotency_key}


def create_checkout_session(*, order_id: str, order_number: str,
                             line_items: list[dict], idempotency_key: str):
    origin = os.environ["SHOP_PUBLIC_ORIGIN"].rstrip("/")
    return stripe.checkout.Session.create(
        mode="payment",
        line_items=line_items,
        client_reference_id=order_id,
        metadata={"order_id": order_id, "order_number": order_number},
        success_url=f"{origin}/checkout/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{origin}/checkout/cancel?order={order_number}",
        billing_address_collection="required",
        shipping_address_collection={"allowed_countries": _csv("STRIPE_ALLOWED_SHIPPING_COUNTRIES")},
        shipping_options=[{"shipping_rate": rate} for rate in _csv("STRIPE_SHIPPING_RATE_IDS")],
        automatic_tax={"enabled": True},
        customer_creation="always",
        expires_at=int(time.time()) + 2100,
        **_stripe_request_options(idempotency_key),
    )


def create_stripe_refund(*, payment_intent: str, amount_minor: int, reason: str | None, idempotency_key: str, order_id: str):
    mode = os.getenv("STRIPE_MODE", "test").lower()
    stripe_credential = os.getenv("STRIPE_SECRET_KEY", "")
    if mode == "test" and not stripe_credential.startswith(("sk_" + "test_")):
        raise RuntimeError("Stripe Test Mode key is not configured")
    if mode == "live" and (
        not secret.startswith(("sk_" + "live_"))
        or os.getenv("ALLOW_LIVE_PAYMENTS", "false").lower() != "true"
        or os.getenv("COMMERCE_LAUNCH_APPROVED", "false").lower() != "true"
    ):
        raise RuntimeError("Live Stripe refunds are not authorized")
    if mode not in {"test", "live"} or not stripe_credential:
        raise RuntimeError("Stripe credentials are not configured")
    return stripe.Refund.create(
        payment_intent=payment_intent,
        amount=amount_minor,
        reason=reason,
        metadata={"order_id": order_id},
        **{"api_key": stripe_credential, "idempotency_key": idempotency_key},
    )
