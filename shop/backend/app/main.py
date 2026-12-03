from __future__ import annotations

import os
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict
from starlette.responses import JSONResponse


class ProductPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    summary: str
    status: Literal["preview_only"]
    price: None = None
    currency: None = None
    availability: Literal["not_confirmed"]


class CatalogPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["demo_catalog"]
    checkout_enabled: Literal[False]
    customer_data_collection_enabled: Literal[False]
    products: list[ProductPreview]
    notices: list[str]


ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "SHOP_ALLOWED_HOSTS", "localhost,127.0.0.1,shop.zeaz.dev"
    ).split(",")
    if host.strip()
]

app = FastAPI(
    title="ZEAZ Shop Catalog API",
    version="0.1.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

CATALOG = CatalogPreview(
    mode="demo_catalog",
    checkout_enabled=False,
    customer_data_collection_enabled=False,
    products=[
        ProductPreview(
            id="stompy-bugs",
            name="Stompy Bugs",
            summary=(
                "Interactive floor-projection game concept. Final product "
                "specifications require verification by the authorized seller."
            ),
            status="preview_only",
            price=None,
            currency=None,
            availability="not_confirmed",
        )
    ],
    notices=[
        "Seller identity, authorization and product rights are not verified.",
        "Product specifications, price, inventory and shipping terms are unconfirmed.",
        "Checkout, payment capture, order creation and customer data collection are disabled.",
    ],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/healthz")
async def healthz():
    return {"status": "ok", "mode": "demo_catalog"}


@app.get("/api/catalog", response_model=CatalogPreview)
async def get_catalog():
    return JSONResponse(
        content=CATALOG.model_dump(),
        headers={"Cache-Control": "public, max-age=60"},
    )
