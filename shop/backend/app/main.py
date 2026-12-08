from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

import stripe
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from .commerce import require_admin
from .db import get_db
from .models import Order, OrderAuditEvent, OrderItem, OrderStatus, Product, StripeRefund, StripeWebhookEvent
from .payments import checkout_configuration_error, checkout_is_enabled, create_checkout_session, create_stripe_refund


logger = logging.getLogger("zeaz.shop.payments")


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    sku: str
    slug: str
    name: str
    description: str
    price_minor: int | None
    currency: str | None
    stock_on_hand: int
    published: bool


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]+$")
    slug: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=10000)
    price_minor: int | None = Field(default=None, ge=1, le=99_999_999)
    currency: str | None = Field(default=None, min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    stock_on_hand: int = Field(default=0, ge=0, le=1000000)
    published: bool = False


class RefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount_minor: int | None = Field(default=None, ge=1, le=2_147_483_647)
    reason: str | None = Field(default=None, pattern=r"^(duplicate|fraudulent|requested_by_customer)$")


class OrderOperationsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str | None = Field(default=None, pattern=r"^(processing|fulfilled)$")
    shipping_carrier: str | None = Field(default=None, max_length=80)
    tracking_number: str | None = Field(default=None, max_length=120)


class OrderOut(BaseModel):
    id: str
    order_number: str
    status: str
    currency: str
    subtotal_minor: int
    total_minor: int
    refunded_minor: int
    customer_name: str | None
    customer_email: str | None
    shipping_address: str | None
    shipping_carrier: str | None
    tracking_number: str | None
    shipped_at: datetime | None
    manual_review_required: bool
    paid_at: datetime | None
    created_at: datetime
    items: list[dict]


class CheckoutItem(BaseModel):
    product_id: str = Field(min_length=36, max_length=36)
    quantity: int = Field(ge=1, le=10)


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[CheckoutItem] = Field(min_length=1, max_length=20)


ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("SHOP_ALLOWED_HOSTS", "localhost,127.0.0.1,shop.zeaz.dev").split(",")
    if host.strip()
]

app = FastAPI(
    title="ZEAZ Shop API",
    version="0.3.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/healthz")
async def healthz():
    return {"status": "ok", "mode": "commerce-core", "checkout_enabled": checkout_is_enabled()}


@app.get("/api/catalog", response_model=list[ProductOut])
def get_catalog(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=100),
):
    products = db.scalars(
        select(Product).where(Product.published.is_(True)).order_by(Product.name).limit(limit)
    ).all()
    return products


@app.get("/api/admin/products", response_model=list[ProductOut], dependencies=[Depends(require_admin)])
def admin_list_products(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=100, ge=1, le=500),
):
    return db.scalars(select(Product).order_by(Product.created_at.desc()).limit(limit)).all()


@app.post("/api/admin/products", response_model=ProductOut, status_code=201, dependencies=[Depends(require_admin)])
def admin_create_product(payload: ProductCreate, db: Annotated[Session, Depends(get_db)]):
    if payload.published and (payload.price_minor is None or payload.currency is None):
        raise HTTPException(status_code=422, detail="Published products require a verified price and currency")
    product = Product(
        sku=payload.sku.strip().upper(),
        slug=payload.slug,
        name=payload.name.strip(),
        description=payload.description.strip(),
        price_minor=payload.price_minor,
        currency=payload.currency,
        stock_on_hand=payload.stock_on_hand,
        reserved_stock=0,
        published=payload.published,
    )
    db.add(product)
    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU or slug already exists") from None
    return product


@app.put("/api/admin/products/{product_id}", response_model=ProductOut, dependencies=[Depends(require_admin)])
def admin_update_product(
    product_id: str,
    payload: ProductCreate,
    db: Annotated[Session, Depends(get_db)],
):
    product = db.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    if payload.published and (payload.price_minor is None or payload.currency is None):
        raise HTTPException(status_code=422, detail="Published products require a verified price and currency")
    if payload.stock_on_hand < product.reserved_stock:
        raise HTTPException(status_code=409, detail="Stock cannot be reduced below active reservations")
    for field, value in payload.model_dump().items():
        setattr(product, field, value.strip().upper() if field == "sku" else value)
    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU or slug already exists") from None
    return product


def _get(value, key, default=None):
    if isinstance(value, dict):
        return value.get(key, default)
    try:
        return value.get(key, default)
    except AttributeError:
        return getattr(value, key, default)


def _release_reservation(db: Session, order: Order) -> None:
    product_ids = sorted({item.product_id for item in order.items})
    products = {
        product.id: product
        for product in db.scalars(
            select(Product).where(Product.id.in_(product_ids)).order_by(Product.id).with_for_update()
        ).all()
    }
    for item in order.items:
        product = products.get(item.product_id)
        if product is not None:
            product.reserved_stock = max(0, product.reserved_stock - item.quantity)


def _mark_paid(db: Session, order: Order, session_object) -> None:
    if order.status == OrderStatus.paid:
        return
    if order.status == OrderStatus.pending_payment:
        product_ids = sorted({item.product_id for item in order.items})
        products_by_id = {
            product.id: product
            for product in db.scalars(
                select(Product).where(Product.id.in_(product_ids)).order_by(Product.id).with_for_update()
            ).all()
        }
        products = [(products_by_id.get(item.product_id), item) for item in order.items]
        inventory_valid = all(
            product is not None
            and product.reserved_stock >= item.quantity
            and product.stock_on_hand >= item.quantity
            for product, item in products
        )
        if inventory_valid:
            for product, item in products:
                product.reserved_stock -= item.quantity
                product.stock_on_hand -= item.quantity
        else:
            order.manual_review_required = True
            logger.error("Payment inventory exception for order_id=%s", order.id)
    else:
        order.manual_review_required = True
        logger.error("Payment received after terminal order state; manual review required order_id=%s", order.id)
    order.status = OrderStatus.paid
    order.paid_at = datetime.now(timezone.utc)
    order.stripe_payment_intent_id = _get(session_object, "payment_intent")


def _apply_checkout_session(db: Session, event_type: str, session_object) -> None:
    metadata = _get(session_object, "metadata", {}) or {}
    order_id = _get(metadata, "order_id") or _get(session_object, "client_reference_id")
    if not order_id:
        logger.warning("Stripe Checkout event missing order reference")
        return
    order = db.scalar(select(Order).where(Order.id == str(order_id)).with_for_update())
    if order is None:
        logger.warning("Stripe Checkout event references unknown order_id=%s", order_id)
        return

    session_id = _get(session_object, "id")
    if order.stripe_checkout_session_id and session_id != order.stripe_checkout_session_id:
        order.manual_review_required = True
        logger.error("Stripe session mismatch for order_id=%s", order.id)
        return
    if not order.stripe_checkout_session_id and session_id:
        order.stripe_checkout_session_id = str(session_id)

    currency = (_get(session_object, "currency") or "").upper()
    subtotal = _get(session_object, "amount_subtotal")
    if currency != order.currency or subtotal != order.subtotal_minor:
        order.manual_review_required = True
        if _get(session_object, "payment_status") == "paid":
            order.status = OrderStatus.paid
            order.paid_at = datetime.now(timezone.utc)
            order.stripe_payment_intent_id = _get(session_object, "payment_intent")
        logger.error("Stripe amount or currency mismatch for order_id=%s", order.id)
        return

    details = _get(session_object, "customer_details", {}) or {}
    shipping = _get(session_object, "shipping_details") or _get(
        _get(session_object, "collected_information", {}) or {}, "shipping_details"
    )
    if _get(details, "name"):
        order.customer_name = _get(details, "name")[:160]
    if _get(details, "email"):
        order.customer_email = _get(details, "email")[:254]
    if shipping:
        address = _get(shipping, "address", {}) or {}
        order.shipping_address = json.dumps({
            "name": _get(shipping, "name"),
            "address": {
                "line1": _get(address, "line1"),
                "line2": _get(address, "line2"),
                "city": _get(address, "city"),
                "state": _get(address, "state"),
                "postal_code": _get(address, "postal_code"),
                "country": _get(address, "country"),
            },
        }, ensure_ascii=False)

    if event_type in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
        payment_status = _get(session_object, "payment_status")
        amount_total = _get(session_object, "amount_total")
        if payment_status == "paid":
            if isinstance(amount_total, int) and order.subtotal_minor <= amount_total <= 2_147_483_647:
                order.total_minor = amount_total
                _mark_paid(db, order, session_object)
            else:
                order.status = OrderStatus.paid
                order.paid_at = datetime.now(timezone.utc)
                order.stripe_payment_intent_id = _get(session_object, "payment_intent")
                order.manual_review_required = True
                logger.error("Paid Checkout amount outside supported range for order_id=%s", order.id)
        elif event_type == "checkout.session.async_payment_succeeded":
            order.manual_review_required = True
            logger.error("Async success event not marked paid by Stripe for order_id=%s", order.id)
    elif event_type in {"checkout.session.async_payment_failed", "checkout.session.expired"}:
        if order.status == OrderStatus.pending_payment:
            _release_reservation(db, order)
            order.status = OrderStatus.cancelled


@app.post("/api/admin/orders/{order_id}/refund", status_code=202, dependencies=[Depends(require_admin)])
def admin_create_refund(
    order_id: str,
    payload: RefundRequest,
    db: Annotated[Session, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    if not idempotency_key or not re.fullmatch(r"[A-Za-z0-9._:-]{16,128}", idempotency_key):
        raise HTTPException(status_code=400, detail="A valid Idempotency-Key header is required")
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    existing = db.scalar(select(StripeRefund).where(StripeRefund.idempotency_key == idempotency_key))
    if existing:
        if existing.order_id != order.id:
            raise HTTPException(status_code=409, detail="Refund idempotency key belongs to another order")
        if existing.status in {"succeeded", "failed"}:
            return {"refund_id": existing.id, "status": existing.status, "amount_minor": existing.amount_minor}
        refund_record = existing
    else:
        if order.status not in {OrderStatus.paid, OrderStatus.processing, OrderStatus.fulfilled}:
            raise HTTPException(status_code=409, detail="Only paid orders can be refunded")
        if not order.stripe_payment_intent_id:
            raise HTTPException(status_code=409, detail="Order has no verified Stripe payment intent")
        pending_minor = sum(
            item.amount_minor for item in db.scalars(
                select(StripeRefund).where(StripeRefund.order_id == order.id, StripeRefund.status.in_(["pending", "requires_action"]))
            ).all()
        )
        refundable = order.total_minor - order.refunded_minor - pending_minor
        amount = payload.amount_minor if payload.amount_minor is not None else refundable
        if amount <= 0 or amount > refundable:
            raise HTTPException(status_code=422, detail="Refund amount exceeds the remaining refundable balance")
        refund_record = StripeRefund(
            order_id=order.id,
            idempotency_key=idempotency_key,
            amount_minor=amount,
            currency=order.currency,
            status="pending",
            reason=payload.reason,
        )
        db.add(refund_record)
        db.commit()
        db.refresh(refund_record)

    try:
        result = create_stripe_refund(
            payment_intent=order.stripe_payment_intent_id,
            amount_minor=refund_record.amount_minor,
            reason=refund_record.reason,
            idempotency_key=f"zeaz-refund-{refund_record.id}",
            order_id=order.id,
        )
    except (stripe.APIConnectionError, stripe.APIError) as exc:
        order.manual_review_required = True
        db.commit()
        logger.error("Stripe refund outcome unknown for order_id=%s error=%s", order.id, type(exc).__name__)
        raise HTTPException(status_code=503, detail={"code": "refund_outcome_unknown", "refund_id": refund_record.id}) from None
    except stripe.StripeError as exc:
        refund_record.status = "failed"
        db.commit()
        logger.error("Stripe refund rejected for order_id=%s error=%s", order.id, type(exc).__name__)
        raise HTTPException(status_code=502, detail="Stripe rejected the refund request") from None

    refund_record.stripe_refund_id = _get(result, "id")
    refund_record.status = _get(result, "status", "pending")
    if refund_record.status == "succeeded":
        db.flush()
        order.refunded_minor = sum(
            item.amount_minor for item in db.scalars(
                select(StripeRefund).where(StripeRefund.order_id == order.id, StripeRefund.status == "succeeded")
            ).all()
        )
        if order.refunded_minor >= order.total_minor:
            order.status = OrderStatus.refunded
    db.add(OrderAuditEvent(
        order_id=order.id,
        actor="admin-api-key",
        action="refund_requested",
        details=json.dumps({"refund_id": refund_record.id, "amount_minor": refund_record.amount_minor, "status": refund_record.status}),
    ))
    db.commit()
    return {"refund_id": refund_record.id, "stripe_refund_id": refund_record.stripe_refund_id, "status": refund_record.status, "amount_minor": refund_record.amount_minor}


@app.get("/api/admin/orders", dependencies=[Depends(require_admin)])
def admin_list_orders(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    status: str | None = Query(default=None, max_length=32),
):
    statement = select(Order).order_by(Order.created_at.desc()).limit(limit)
    if status:
        try:
            parsed_status = OrderStatus(status)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid order status") from None
        statement = select(Order).where(Order.status == parsed_status).order_by(Order.created_at.desc()).limit(limit)
    orders = db.scalars(statement).all()
    return [_serialize_order(order) for order in orders]


@app.get("/api/admin/orders/{order_id}", dependencies=[Depends(require_admin)])
def admin_get_order(order_id: str, db: Annotated[Session, Depends(get_db)]):
    order = db.scalar(select(Order).where(Order.id == order_id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    events = db.scalars(
        select(OrderAuditEvent).where(OrderAuditEvent.order_id == order.id).order_by(OrderAuditEvent.created_at.desc()).limit(100)
    ).all()
    result = _serialize_order(order)
    result["audit"] = [{"actor": e.actor, "action": e.action, "details": e.details, "created_at": e.created_at.isoformat()} for e in events]
    return result


def _serialize_order(order: Order) -> dict:
    return {
        "id": order.id,
        "order_number": order.order_number,
        "status": order.status.value,
        "currency": order.currency,
        "subtotal_minor": order.subtotal_minor,
        "total_minor": order.total_minor,
        "refunded_minor": order.refunded_minor,
        "customer_name": order.customer_name,
        "customer_email": order.customer_email,
        "shipping_address": order.shipping_address,
        "shipping_carrier": order.shipping_carrier,
        "tracking_number": order.tracking_number,
        "shipped_at": order.shipped_at.isoformat() if order.shipped_at else None,
        "manual_review_required": order.manual_review_required,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "created_at": order.created_at.isoformat(),
        "items": [{
            "sku": item.sku_snapshot,
            "name": item.name_snapshot,
            "quantity": item.quantity,
            "unit_price_minor": item.unit_price_minor,
            "line_total_minor": item.line_total_minor,
        } for item in order.items],
    }


@app.patch("/api/admin/orders/{order_id}", dependencies=[Depends(require_admin)])
def admin_update_order(
    order_id: str,
    payload: OrderOperationsUpdate,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.manual_review_required:
        raise HTTPException(status_code=409, detail="Order requires payment/inventory reconciliation before fulfillment")
    if payload.shipping_carrier is not None:
        order.shipping_carrier = payload.shipping_carrier.strip() or None
    if payload.tracking_number is not None:
        order.tracking_number = payload.tracking_number.strip() or None
    action = "shipping_details_updated"
    if payload.status:
        target = OrderStatus(payload.status)
        if target == OrderStatus.processing and order.status != OrderStatus.paid:
            raise HTTPException(status_code=409, detail="Only paid orders can enter processing")
        if target == OrderStatus.fulfilled:
            if order.status not in {OrderStatus.paid, OrderStatus.processing}:
                raise HTTPException(status_code=409, detail="Only paid or processing orders can be fulfilled")
            if not order.shipping_carrier or not order.tracking_number:
                raise HTTPException(status_code=422, detail="Carrier and tracking number are required before fulfillment")
            order.shipped_at = datetime.now(timezone.utc)
        order.status = target
        action = "status_changed"
    event = OrderAuditEvent(
        order_id=order.id,
        actor="admin-api-key",
        action=action,
        details=json.dumps({
            "status": order.status.value,
            "shipping_carrier": order.shipping_carrier,
            "tracking_number": order.tracking_number,
        }, ensure_ascii=False),
    )
    db.add(event)
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@app.post("/api/checkout/session", status_code=201)
def create_checkout(
    payload: CheckoutRequest,
    db: Annotated[Session, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    config_error = checkout_configuration_error()
    if config_error:
        raise HTTPException(status_code=503, detail={"code": "checkout_unavailable", "reason": config_error})
    if not idempotency_key or not re.fullmatch(r"[A-Za-z0-9._:-]{16,128}", idempotency_key):
        raise HTTPException(status_code=400, detail="A valid Idempotency-Key header is required")

    requested = {item.product_id: item.quantity for item in payload.items}
    if len(requested) != len(payload.items):
        raise HTTPException(status_code=422, detail="Duplicate product IDs are not allowed")

    order = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
    if order is not None:
        existing_items = {item.product_id: item.quantity for item in order.items}
        if existing_items != requested:
            raise HTTPException(status_code=409, detail="Idempotency key was already used for a different cart")
        if order.status != OrderStatus.pending_payment:
            raise HTTPException(status_code=409, detail="This checkout attempt is no longer payable")
        if order.stripe_checkout_url:
            return {"order_number": order.order_number, "checkout_url": order.stripe_checkout_url}
    else:
        products = db.scalars(
            select(Product).where(Product.id.in_(requested)).with_for_update()
        ).all()
        product_map = {product.id: product for product in products}
        if len(product_map) != len(requested):
            raise HTTPException(status_code=404, detail="One or more products were not found")
        currencies = set()
        subtotal = 0
        for product_id, quantity in requested.items():
            product = product_map[product_id]
            if not product.published or product.price_minor is None or not product.currency:
                raise HTTPException(status_code=409, detail="A selected product is not purchasable")
            if product.stock_on_hand - product.reserved_stock < quantity:
                raise HTTPException(status_code=409, detail="Insufficient available inventory")
            currencies.add(product.currency)
            subtotal += product.price_minor * quantity
        if len(currencies) != 1:
            raise HTTPException(status_code=409, detail="All cart items must use the same currency")
        if subtotal > 99_999_999:
            raise HTTPException(status_code=422, detail="Cart subtotal exceeds the supported payment limit")
        currency = currencies.pop()
        order = Order(
            id=str(uuid4()),
            order_number="ZSH-" + uuid4().hex[:10].upper(),
            idempotency_key=idempotency_key,
            status=OrderStatus.pending_payment,
            currency=currency,
            subtotal_minor=subtotal,
            total_minor=subtotal,
        )
        for product_id, quantity in requested.items():
            product = product_map[product_id]
            product.reserved_stock += quantity
            order.items.append(OrderItem(
                product_id=product.id,
                sku_snapshot=product.sku,
                name_snapshot=product.name,
                unit_price_minor=product.price_minor,
                quantity=quantity,
                line_total_minor=product.price_minor * quantity,
            ))
        db.add(order)
        try:
            db.commit()
            db.refresh(order)
        except IntegrityError:
            db.rollback()
            order = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
            if order is None:
                raise HTTPException(status_code=409, detail="Checkout request conflicted; retry with the same idempotency key") from None
            existing_items = {item.product_id: item.quantity for item in order.items}
            if existing_items != requested:
                raise HTTPException(status_code=409, detail="Idempotency key was already used for a different cart")

    stripe_lines = [
        {
            "quantity": item.quantity,
            "price_data": {
                "currency": order.currency.lower(),
                "unit_amount": item.unit_price_minor,
                "product_data": {"name": item.name_snapshot, "metadata": {"sku": item.sku_snapshot}},
            },
        }
        for item in order.items
    ]
    try:
        session = create_checkout_session(
            order_id=order.id,
            order_number=order.order_number,
            line_items=stripe_lines,
            idempotency_key=f"zeaz-shop-{order.id}",
        )
    except (stripe.APIConnectionError, stripe.APIError) as exc:
        # The request may have reached Stripe even when the response was lost.
        # Keep the inventory reservation and retry with the same Stripe idempotency key.
        logger.error("Stripe Checkout outcome is unknown: %s", type(exc).__name__)
        order.manual_review_required = True
        db.commit()
        raise HTTPException(
            status_code=503,
            detail={"code": "checkout_outcome_unknown", "message": "Retry with the same Idempotency-Key or reconcile the Stripe session"},
        ) from None
    except stripe.StripeError as exc:
        logger.error("Stripe Checkout creation rejected: %s", type(exc).__name__)
        if order.status == OrderStatus.pending_payment:
            _release_reservation(db, order)
            order.status = OrderStatus.cancelled
            db.commit()
        raise HTTPException(status_code=502, detail="Payment provider rejected the Checkout request") from None

    session_id = _get(session, "id")
    checkout_url = _get(session, "url")
    if not session_id or not checkout_url or not str(checkout_url).startswith("https://"):
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid Checkout Session")
    order.stripe_checkout_session_id = str(session_id)
    order.stripe_checkout_url = str(checkout_url)
    db.commit()
    return {"order_number": order.order_number, "checkout_url": order.stripe_checkout_url}


@app.post("/api/webhooks/stripe")
async def stripe_webhook(request: Request, db: Annotated[Session, Depends(get_db)]):
    body = await request.body()
    if len(body) > 1_000_000:
        raise HTTPException(status_code=413, detail="Webhook payload too large")
    signature = request.headers.get("stripe-signature")
    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    if not webhook_secret or not signature:
        raise HTTPException(status_code=400, detail="Webhook signature is required")
    try:
        event = stripe.Webhook.construct_event(body, signature, webhook_secret)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid webhook signature or payload") from None

    event_id = _get(event, "id")
    event_type = _get(event, "type")
    event_livemode = _get(event, "livemode")
    expected_livemode = os.getenv("STRIPE_MODE", "test").lower() == "live"
    if not event_id or not event_type or not isinstance(event_livemode, bool):
        raise HTTPException(status_code=400, detail="Invalid Stripe event envelope")
    if event_livemode != expected_livemode:
        raise HTTPException(status_code=400, detail="Stripe event mode does not match the configured environment")
    webhook_record = StripeWebhookEvent(id=str(event_id), event_type=str(event_type), processing_status="received")
    db.add(webhook_record)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"received": True, "duplicate": True}

    data = _get(event, "data", {}) or {}
    session_object = _get(data, "object", {}) or {}
    if event_type in {
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
        "checkout.session.async_payment_failed",
        "checkout.session.expired",
    }:
        _apply_checkout_session(db, str(event_type), session_object)
        webhook_record.processing_status = "processed"
    elif event_type in {"refund.updated", "refund.failed"}:
        refund_object = session_object
        stripe_refund_id = _get(refund_object, "id")
        refund_record = db.scalar(select(StripeRefund).where(StripeRefund.stripe_refund_id == stripe_refund_id).with_for_update())
        if refund_record is None:
            payment_intent = _get(refund_object, "payment_intent")
            order = db.scalar(select(Order).where(Order.stripe_payment_intent_id == payment_intent).with_for_update()) if payment_intent else None
            if order:
                order.manual_review_required = True
                logger.error("Unmatched Stripe refund webhook for order_id=%s", order.id)
        else:
            order = db.scalar(select(Order).where(Order.id == refund_record.order_id).with_for_update())
            refund_amount = _get(refund_object, "amount")
            refund_currency = (_get(refund_object, "currency") or "").upper()
            if refund_amount != refund_record.amount_minor or refund_currency != refund_record.currency:
                if order:
                    order.manual_review_required = True
                logger.error("Stripe refund amount/currency mismatch for refund_id=%s", refund_record.id)
            else:
                status = _get(refund_object, "status", "failed" if event_type == "refund.failed" else "pending")
                refund_record.status = str(status)
            if order and refund_record.status == "succeeded":
                db.flush()
                order.refunded_minor = sum(
                    item.amount_minor for item in db.scalars(
                        select(StripeRefund).where(StripeRefund.order_id == order.id, StripeRefund.status == "succeeded")
                    ).all()
                )
                if order.refunded_minor >= order.total_minor:
                    order.status = OrderStatus.refunded
        webhook_record.processing_status = "processed"
    else:
        webhook_record.processing_status = "ignored"
    webhook_record.processed_at = datetime.now(timezone.utc)
    db.commit()
    return {"received": True, "duplicate": False}


@app.get("/api/commerce/status")
async def commerce_status():
    provider = os.getenv("PAYMENT_PROVIDER", "disabled").lower()
    return JSONResponse({
        "catalog": "database",
        "checkout_enabled": checkout_is_enabled() and provider == "stripe",
        "payment_provider": provider,
        "payment_integration": "stripe_checkout_and_webhook",
        "order_creation_enabled": checkout_is_enabled(),
        "customer_data_collection_enabled": checkout_is_enabled(),
        "reason": checkout_configuration_error(),
    })
