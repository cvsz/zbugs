from __future__ import annotations

import os
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from .commerce import require_admin
from .db import get_db
from .models import Product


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
    price_minor: int | None = Field(default=None, ge=1)
    currency: str | None = Field(default=None, min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    stock_on_hand: int = Field(default=0, ge=0, le=1000000)
    published: bool = False


ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("SHOP_ALLOWED_HOSTS", "localhost,127.0.0.1,shop.zeaz.dev").split(",")
    if host.strip()
]

app = FastAPI(
    title="ZEAZ Shop API",
    version="0.2.0",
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
    return {"status": "ok", "mode": "commerce-core", "checkout_enabled": False}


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
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    if payload.published and (payload.price_minor is None or payload.currency is None):
        raise HTTPException(status_code=422, detail="Published products require a verified price and currency")
    for field, value in payload.model_dump().items():
        setattr(product, field, value.strip().upper() if field == "sku" else value)
    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU or slug already exists") from None
    return product


@app.get("/api/commerce/status")
async def commerce_status():
    provider = os.getenv("PAYMENT_PROVIDER", "disabled").lower()
    return JSONResponse({
        "catalog": "database",
        "checkout_enabled": False,
        "payment_provider": provider,
        "payment_integration": "sdk_configured_adapter_pending" if provider == "stripe" else "not_configured",
        "order_creation_enabled": False,
        "customer_data_collection_enabled": False,
        "reason": "Checkout remains disabled until Stripe checkout, signed webhooks, order lifecycle, seller, tax, shipping and privacy gates are verified.",
    })
