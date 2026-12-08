import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    app.state.test_engine = engine

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setenv("SHOP_ADMIN_API_KEY", "test-admin-secret")
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_health_endpoint_reports_checkout_disabled(client):
    response = client.get("/api/healthz", headers={"host": "shop.zeaz.dev"})
    assert response.status_code == 200
    assert response.json()["checkout_enabled"] is False
    assert response.headers["x-frame-options"] == "DENY"


def test_public_catalog_only_shows_published_products(client):
    headers = {"host": "shop.zeaz.dev", "x-shop-admin-key": "test-admin-secret"}
    payload = {
        "sku": "STOMP-001",
        "slug": "stompy-bugs",
        "name": "Stompy Bugs",
        "description": "Verified product description",
        "price_minor": 129900,
        "currency": "THB",
        "stock_on_hand": 5,
        "published": True,
    }
    created = client.post("/api/admin/products", json=payload, headers=headers)
    assert created.status_code == 201
    catalog = client.get("/api/catalog", headers={"host": "shop.zeaz.dev"})
    assert catalog.status_code == 200
    assert catalog.json()[0]["sku"] == "STOMP-001"
    assert catalog.json()[0]["price_minor"] == 129900


def test_admin_requires_secret(client):
    response = client.get("/api/admin/products", headers={"host": "shop.zeaz.dev"})
    assert response.status_code == 401


def test_cannot_publish_product_without_price_and_currency(client):
    headers = {"host": "shop.zeaz.dev", "x-shop-admin-key": "test-admin-secret"}
    payload = {
        "sku": "STOMP-002",
        "slug": "stompy-bugs-no-price",
        "name": "Stompy Bugs",
        "published": True,
    }
    response = client.post("/api/admin/products", json=payload, headers=headers)
    assert response.status_code == 422


def test_duplicate_sku_or_slug_is_rejected(client):
    headers = {"host": "shop.zeaz.dev", "x-shop-admin-key": "test-admin-secret"}
    payload = {
        "sku": "STOMP-003",
        "slug": "stompy-bugs-duplicate",
        "name": "Stompy Bugs",
        "price_minor": 129900,
        "currency": "THB",
        "published": False,
    }
    assert client.post("/api/admin/products", json=payload, headers=headers).status_code == 201
    assert client.post("/api/admin/products", json=payload, headers=headers).status_code == 409


def test_unknown_host_is_rejected(client):
    response = client.get("/api/catalog", headers={"host": "attacker.invalid"})
    assert response.status_code == 400


def _enable_stripe_test_mode(monkeypatch):
    monkeypatch.setenv("PAYMENT_PROVIDER", "stripe")
    monkeypatch.setenv("CHECKOUT_ENABLED", "true")
    monkeypatch.setenv("ORDER_CREATION_ENABLED", "true")
    monkeypatch.setenv("PAYMENT_CAPTURE_ENABLED", "true")
    monkeypatch.setenv("CUSTOMER_DATA_COLLECTION_ENABLED", "true")
    monkeypatch.setenv("STRIPE_MODE", "test")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_unit_test_key")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_unit_test_secret")
    monkeypatch.setenv("SHOP_PUBLIC_ORIGIN", "https://shop.zeaz.dev")
    monkeypatch.setenv("STRIPE_ALLOWED_SHIPPING_COUNTRIES", "TH")
    monkeypatch.setenv("STRIPE_SHIPPING_RATE_IDS", "shr_test_shipping")
    monkeypatch.setenv("STRIPE_AUTOMATIC_TAX_ENABLED", "true")


def _create_test_product(client, stock=5):
    headers = {"host": "shop.zeaz.dev", "x-shop-admin-key": "test-admin-secret"}
    response = client.post("/api/admin/products", json={
        "sku": "STRIPE-001",
        "slug": "stripe-test-product",
        "name": "Stripe Test Product",
        "description": "Test-only product",
        "price_minor": 129900,
        "currency": "THB",
        "stock_on_hand": stock,
        "published": True,
    }, headers=headers)
    assert response.status_code == 201
    return response.json()["id"]


def test_checkout_is_fail_closed_without_stripe_configuration(client):
    response = client.post(
        "/api/checkout/session",
        json={"items": [{"product_id": "00000000-0000-0000-0000-000000000000", "quantity": 1}]},
        headers={"host": "shop.zeaz.dev", "idempotency-key": "checkout-disabled-key-001"},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["reason"] == "checkout_disabled"


def test_stripe_checkout_and_webhook_are_idempotent(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import Order, OrderStatus, Product, StripeWebhookEvent

    _enable_stripe_test_mode(monkeypatch)
    product_id = _create_test_product(client)
    stripe_calls = []

    def fake_create_checkout_session(**kwargs):
        stripe_calls.append(kwargs)
        return {"id": "cs_test_123", "url": "https://checkout.stripe.com/c/pay/cs_test_123"}

    monkeypatch.setattr("app.main.create_checkout_session", fake_create_checkout_session)
    request_headers = {
        "host": "shop.zeaz.dev",
        "idempotency-key": "checkout-test-idempotency-0001",
    }
    payload = {"items": [{"product_id": product_id, "quantity": 1}]}
    first = client.post("/api/checkout/session", json=payload, headers=request_headers)
    second = client.post("/api/checkout/session", json=payload, headers=request_headers)
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json() == second.json()
    assert len(stripe_calls) == 1

    with Session(client.app.state.test_engine) as db:
        order = db.scalar(select(Order))
        assert order.status == OrderStatus.pending_payment
        assert order.stripe_checkout_session_id == "cs_test_123"
        assert db.get(Product, product_id).reserved_stock == 1
        order_id = order.id

    event = {
        "id": "evt_test_checkout_paid_001",
        "type": "checkout.session.completed",
        "livemode": False,
        "data": {"object": {
            "id": "cs_test_123",
            "client_reference_id": order_id,
            "metadata": {"order_id": order_id},
            "currency": "thb",
            "amount_subtotal": 129900,
            "amount_total": 139900,
            "payment_status": "paid",
            "payment_intent": "pi_test_123",
            "customer_details": {"name": "Test Customer", "email": "customer@example.test"},
            "shipping_details": {
                "name": "Test Customer",
                "address": {"line1": "1 Test Road", "city": "Bangkok", "postal_code": "10900", "country": "TH"},
            },
        }},
    }
    monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: event)
    webhook_headers = {"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"}
    delivered = client.post("/api/webhooks/stripe", content=b"{}", headers=webhook_headers)
    duplicate = client.post("/api/webhooks/stripe", content=b"{}", headers=webhook_headers)
    assert delivered.status_code == 200
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True

    with Session(client.app.state.test_engine) as db:
        order = db.get(Order, order_id)
        product = db.get(Product, product_id)
        assert order.status == OrderStatus.paid
        assert order.total_minor == 139900
        assert order.customer_email == "customer@example.test"
        assert order.shipping_address is not None
        assert product.stock_on_hand == 4
        assert product.reserved_stock == 0
        assert len(db.scalars(select(StripeWebhookEvent)).all()) == 1


def test_stripe_webhook_rejects_invalid_signature(client, monkeypatch):
    import json
    _enable_stripe_test_mode(monkeypatch)
    body = json.dumps({
        "id": "evt_invalid_signature",
        "object": "event",
        "type": "customer.created",
        "data": {"object": {"id": "cus_test", "object": "customer"}},
    }, separators=(",", ":"))
    response = client.post(
        "/api/webhooks/stripe",
        content=body.encode(),
        headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=invalid"},
    )
    assert response.status_code == 400


def test_stripe_webhook_verifies_real_signature_on_raw_body(client, monkeypatch):
    import json
    import stripe

    _enable_stripe_test_mode(monkeypatch)
    body = json.dumps({
        "id": "evt_signed_test_001",
        "object": "event",
        "type": "customer.created",
        "created": 1760000000,
        "livemode": False,
        "pending_webhooks": 1,
        "request": None,
        "data": {"object": {"id": "cus_test", "object": "customer"}},
    }, separators=(",", ":"))
    signature = stripe.WebhookSignature.generate_signature_header(body, "whsec_unit_test_secret")
    response = client.post(
        "/api/webhooks/stripe",
        content=body.encode(),
        headers={"host": "shop.zeaz.dev", "stripe-signature": signature},
    )
    assert response.status_code == 200
    assert response.json()["received"] is True


def test_stripe_checkout_releases_inventory_after_expired_session(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import Order, OrderStatus, Product

    _enable_stripe_test_mode(monkeypatch)
    product_id = _create_test_product(client)
    monkeypatch.setattr(
        "app.main.create_checkout_session",
        lambda **kwargs: {"id": "cs_test_expired", "url": "https://checkout.stripe.com/c/pay/cs_test_expired"},
    )
    response = client.post(
        "/api/checkout/session",
        json={"items": [{"product_id": product_id, "quantity": 2}]},
        headers={"host": "shop.zeaz.dev", "idempotency-key": "checkout-expiry-test-0001"},
    )
    assert response.status_code == 201
    with Session(client.app.state.test_engine) as db:
        order = db.scalar(select(Order))
        order_id = order.id

    event = {
        "id": "evt_test_checkout_expired_001",
        "type": "checkout.session.expired",
        "livemode": False,
        "data": {"object": {
            "id": "cs_test_expired",
            "client_reference_id": order_id,
            "metadata": {"order_id": order_id},
            "currency": "thb",
            "amount_subtotal": 259800,
        }},
    }
    monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: event)
    expired = client.post(
        "/api/webhooks/stripe",
        content=b"{}",
        headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"},
    )
    assert expired.status_code == 200
    with Session(client.app.state.test_engine) as db:
        order = db.get(Order, order_id)
        product = db.get(Product, product_id)
        assert order.status == OrderStatus.cancelled
        assert product.stock_on_hand == 5
        assert product.reserved_stock == 0


def test_stripe_webhook_rejects_event_from_wrong_mode(client, monkeypatch):
    _enable_stripe_test_mode(monkeypatch)
    event = {
        "id": "evt_wrong_mode",
        "type": "customer.created",
        "livemode": True,
        "data": {"object": {"id": "cus_live", "object": "customer"}},
    }
    monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: event)
    response = client.post(
        "/api/webhooks/stripe",
        content=b"{}",
        headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"},
    )
    assert response.status_code == 400
    assert "mode does not match" in response.json()["detail"]


def test_checkout_connection_timeout_keeps_reservation_and_accepts_late_payment(client, monkeypatch):
    import stripe
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import Order, OrderStatus, Product

    _enable_stripe_test_mode(monkeypatch)
    product_id = _create_test_product(client)

    def timeout(**kwargs):
        raise stripe.APIConnectionError(message="simulated timeout")

    monkeypatch.setattr("app.main.create_checkout_session", timeout)
    response = client.post(
        "/api/checkout/session",
        json={"items": [{"product_id": product_id, "quantity": 1}]},
        headers={"host": "shop.zeaz.dev", "idempotency-key": "checkout-timeout-test-0001"},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "checkout_outcome_unknown"

    with Session(client.app.state.test_engine) as db:
        order = db.scalar(select(Order))
        order_id = order.id
        assert order.status == OrderStatus.pending_payment
        assert order.manual_review_required is True
        assert db.get(Product, product_id).reserved_stock == 1

    event = {
        "id": "evt_late_payment_after_timeout",
        "type": "checkout.session.completed",
        "livemode": False,
        "data": {"object": {
            "id": "cs_test_after_timeout",
            "client_reference_id": order_id,
            "metadata": {"order_id": order_id},
            "currency": "thb",
            "amount_subtotal": 129900,
            "amount_total": 139900,
            "payment_status": "paid",
            "payment_intent": "pi_test_after_timeout",
        }},
    }
    monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: event)
    delivered = client.post(
        "/api/webhooks/stripe",
        content=b"{}",
        headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"},
    )
    assert delivered.status_code == 200
    with Session(client.app.state.test_engine) as db:
        order = db.get(Order, order_id)
        product = db.get(Product, product_id)
        assert order.status == OrderStatus.paid
        assert order.manual_review_required is True
        assert order.stripe_checkout_session_id == "cs_test_after_timeout"
        assert product.stock_on_hand == 4
        assert product.reserved_stock == 0


def test_admin_order_workflow_requires_payment_and_tracking(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import Order, OrderAuditEvent, OrderStatus

    _enable_stripe_test_mode(monkeypatch)
    product_id = _create_test_product(client)
    monkeypatch.setattr(
        "app.main.create_checkout_session",
        lambda **kwargs: {"id": "cs_ops_001", "url": "https://checkout.stripe.com/c/pay/cs_ops_001"},
    )
    headers = {"host": "shop.zeaz.dev", "idempotency-key": "checkout-order-ops-000001"}
    created = client.post("/api/checkout/session", json={"items": [{"product_id": product_id, "quantity": 1}]}, headers=headers)
    assert created.status_code == 201

    with Session(client.app.state.test_engine) as db:
        order = db.scalar(select(Order))
        order_id = order.id
    paid_event = {
        "id": "evt_ops_paid_001", "type": "checkout.session.completed", "livemode": False,
        "data": {"object": {
            "id": "cs_ops_001", "client_reference_id": order_id, "metadata": {"order_id": order_id},
            "currency": "thb", "amount_subtotal": 129900, "amount_total": 129900,
            "payment_status": "paid", "payment_intent": "pi_ops_001",
        }},
    }
    monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: paid_event)
    assert client.post("/api/webhooks/stripe", content=b"{}", headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"}).status_code == 200

    admin = {"host": "shop.zeaz.dev", "x-shop-admin-key": "test-admin-secret"}
    listed = client.get("/api/admin/orders", headers=admin)
    assert listed.status_code == 200
    assert listed.json()[0]["order_number"] == created.json()["order_number"]

    invalid = client.patch(f"/api/admin/orders/{order_id}", json={"status": "fulfilled"}, headers=admin)
    assert invalid.status_code == 422
    missing_tracking = client.patch(f"/api/admin/orders/{order_id}", json={"status": "fulfilled"}, headers=admin)
    assert missing_tracking.status_code == 422

    processing = client.patch(f"/api/admin/orders/{order_id}", json={"status": "processing"}, headers=admin)
    assert processing.status_code == 200
    shipped = client.patch(
        f"/api/admin/orders/{order_id}",
        json={"status": "fulfilled", "shipping_carrier": "Test Carrier", "tracking_number": "TRACK-0001"},
        headers=admin,
    )
    assert shipped.status_code == 200
    assert shipped.json()["status"] == "fulfilled"
    assert shipped.json()["tracking_number"] == "TRACK-0001"
    with Session(client.app.state.test_engine) as db:
        order = db.get(Order, order_id)
        assert order.status == OrderStatus.fulfilled
        assert order.shipped_at is not None
        events = db.scalars(select(OrderAuditEvent).where(OrderAuditEvent.order_id == order_id)).all()
        assert len(events) == 2


def test_manual_review_order_cannot_be_fulfilled(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import Order

    _enable_stripe_test_mode(monkeypatch)
    product_id = _create_test_product(client)
    monkeypatch.setattr(
        "app.main.create_checkout_session",
        lambda **kwargs: {"id": "cs_review_001", "url": "https://checkout.stripe.com/c/pay/cs_review_001"},
    )
    response = client.post(
        "/api/checkout/session",
        json={"items": [{"product_id": product_id, "quantity": 1}]},
        headers={"host": "shop.zeaz.dev", "idempotency-key": "checkout-manual-review-0001"},
    )
    assert response.status_code == 201
    with Session(client.app.state.test_engine) as db:
        order = db.scalar(select(Order))
        order.manual_review_required = True
        order_id = order.id
        db.commit()
    admin = {"host": "shop.zeaz.dev", "x-shop-admin-key": "test-admin-secret"}
    blocked = client.patch(
        f"/api/admin/orders/{order_id}",
        json={"status": "processing"},
        headers=admin,
    )
    assert blocked.status_code == 409


def test_admin_refund_is_idempotent_and_bounded_by_paid_total(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import Order, OrderStatus, StripeRefund

    _enable_stripe_test_mode(monkeypatch)
    product_id = _create_test_product(client)
    monkeypatch.setattr(
        "app.main.create_checkout_session",
        lambda **kwargs: {"id": "cs_refund_001", "url": "https://checkout.stripe.com/c/pay/cs_refund_001"},
    )
    created = client.post(
        "/api/checkout/session",
        json={"items": [{"product_id": product_id, "quantity": 1}]},
        headers={"host": "shop.zeaz.dev", "idempotency-key": "checkout-refund-order-0001"},
    )
    assert created.status_code == 201
    with Session(client.app.state.test_engine) as db:
        order = db.scalar(select(Order))
        order_id = order.id
    event = {
        "id": "evt_refund_order_paid", "type": "checkout.session.completed", "livemode": False,
        "data": {"object": {
            "id": "cs_refund_001", "client_reference_id": order_id, "metadata": {"order_id": order_id},
            "currency": "thb", "amount_subtotal": 129900, "amount_total": 129900,
            "payment_status": "paid", "payment_intent": "pi_refund_001",
        }},
    }
    monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: event)
    assert client.post("/api/webhooks/stripe", content=b"{}", headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"}).status_code == 200

    calls = []
    def fake_refund(**kwargs):
        calls.append(kwargs)
        return {"id": "re_test_001", "status": "succeeded"}
    monkeypatch.setattr("app.main.create_stripe_refund", fake_refund)
    headers = {"host": "shop.zeaz.dev", "x-shop-admin-key": "test-admin-secret", "idempotency-key": "refund-idempotency-000001"}
    refunded = client.post(f"/api/admin/orders/{order_id}/refund", json={"amount_minor": 50000, "reason": "requested_by_customer"}, headers=headers)
    duplicate = client.post(f"/api/admin/orders/{order_id}/refund", json={"amount_minor": 50000, "reason": "requested_by_customer"}, headers=headers)
    assert refunded.status_code == 202
    assert refunded.json()["status"] == "succeeded"
    assert duplicate.status_code == 202
    assert duplicate.json()["refund_id"] == refunded.json()["refund_id"]
    assert len(calls) == 1
    assert calls[0]["amount_minor"] == 50000
    assert calls[0]["order_id"] == order_id

    too_much = client.post(
        f"/api/admin/orders/{order_id}/refund",
        json={"amount_minor": 80000},
        headers={**headers, "idempotency-key": "refund-idempotency-000002"},
    )
    assert too_much.status_code == 422
    with Session(client.app.state.test_engine) as db:
        order = db.get(Order, order_id)
        assert order.refunded_minor == 50000
        assert order.status == OrderStatus.paid
        assert len(db.scalars(select(StripeRefund)).all()) == 1


def test_refund_webhook_reconciles_amount_and_flags_mismatch(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import Order, StripeRefund

    _enable_stripe_test_mode(monkeypatch)
    product_id = _create_test_product(client)
    monkeypatch.setattr(
        "app.main.create_checkout_session",
        lambda **kwargs: {"id": "cs_refund_webhook", "url": "https://checkout.stripe.com/c/pay/cs_refund_webhook"},
    )
    created = client.post(
        "/api/checkout/session",
        json={"items": [{"product_id": product_id, "quantity": 1}]},
        headers={"host": "shop.zeaz.dev", "idempotency-key": "checkout-refund-webhook-0001"},
    )
    with Session(client.app.state.test_engine) as db:
        order = db.scalar(select(Order))
        order_id = order.id
    paid = {
        "id": "evt_refund_webhook_paid", "type": "checkout.session.completed", "livemode": False,
        "data": {"object": {
            "id": "cs_refund_webhook", "client_reference_id": order_id, "metadata": {"order_id": order_id},
            "currency": "thb", "amount_subtotal": 129900, "amount_total": 129900,
            "payment_status": "paid", "payment_intent": "pi_refund_webhook",
        }},
    }
    monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: paid)
    assert client.post("/api/webhooks/stripe", content=b"{}", headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"}).status_code == 200

    with Session(client.app.state.test_engine) as db:
        db.add(StripeRefund(
            order_id=order_id, idempotency_key="refund-webhook-valid-0001",
            stripe_refund_id="re_refund_valid", amount_minor=50000, currency="THB", status="pending",
        ))
        db.add(StripeRefund(
            order_id=order_id, idempotency_key="refund-webhook-mismatch-01",
            stripe_refund_id="re_refund_mismatch", amount_minor=10000, currency="THB", status="pending",
        ))
        db.commit()

    def send_refund(event_id, refund_id, amount):
        event = {
            "id": event_id, "type": "refund.updated", "livemode": False,
            "data": {"object": {
                "id": refund_id, "amount": amount, "currency": "thb",
                "status": "succeeded", "payment_intent": "pi_refund_webhook",
            }},
        }
        monkeypatch.setattr("app.main.stripe.Webhook.construct_event", lambda *args, **kwargs: event)
        return client.post("/api/webhooks/stripe", content=b"{}", headers={"host": "shop.zeaz.dev", "stripe-signature": "t=1,v1=test"})

    valid = send_refund("evt_refund_valid", "re_refund_valid", 50000)
    assert valid.status_code == 200
    with Session(client.app.state.test_engine) as db:
        order = db.get(Order, order_id)
        assert order.refunded_minor == 50000
        assert order.manual_review_required is False

    mismatch = send_refund("evt_refund_mismatch", "re_refund_mismatch", 9999)
    assert mismatch.status_code == 200
    with Session(client.app.state.test_engine) as db:
        order = db.get(Order, order_id)
        refund = db.scalar(select(StripeRefund).where(StripeRefund.stripe_refund_id == "re_refund_mismatch"))
        assert order.refunded_minor == 50000
        assert order.manual_review_required is True
        assert refund.status == "pending"
