from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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


@app.get("/health/live", tags=["health"])
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
async def readiness() -> dict[str, str]:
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
