import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from redis import Redis
from redis.exceptions import RedisError

from app.database import database_is_ready

app = FastAPI(
    title="zBugs Commerce API",
    version="0.1.0",
    description="Demo-only API. Checkout, payment capture, and customer data collection are disabled.",
    docs_url="/api/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)


def redis_is_ready() -> bool:
    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        return True
    try:
        with Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2) as client:
            return bool(client.ping())
    except RedisError:
        return False


@app.get("/health/live", tags=["health"])
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
async def readiness() -> dict[str, str]:
    if os.getenv("DATABASE_URL") and not database_is_ready():
        raise HTTPException(status_code=503, detail="database_not_ready")
    if not redis_is_ready():
        raise HTTPException(status_code=503, detail="redis_not_ready")
    return {"status": "ready", "mode": "demo"}


@app.get("/api/v1/products", tags=["catalog"])
async def list_products() -> dict[str, object]:
    return {
        "mode": "demo",
        "items": [
            {
                "slug": "stompy-bugs",
                "name": "Interactive Floor Projector — Demo Listing",
                "description": "Placeholder catalog entry. Product rights and specifications are unverified.",
                "price": None,
                "currency": None,
                "purchasable": False,
            }
        ],
    }
