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
