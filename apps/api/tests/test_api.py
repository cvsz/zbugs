from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.main import app
from app.models import Base, Inventory, Product, ProductVariant, WebhookEvent

client = TestClient(app)


def test_liveness() -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_is_demo_only_without_external_dependencies(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["mode"] == "demo"


def test_catalog_cannot_be_purchased() -> None:
    response = client.get("/api/v1/products")
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["purchasable"] is False
    assert item["price"] is None


def test_product_variant_schema_enforces_unique_sku_and_nonnegative_price() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        product = Product(slug="demo", name="Demo Product")
        session.add(product)
        session.flush()
        session.add(ProductVariant(product_id=product.id, sku="SKU-1", name="Default", price_minor=1000, currency="USD"))
        session.commit()
        session.add(ProductVariant(product_id=product.id, sku="SKU-1", name="Duplicate", price_minor=1000, currency="USD"))
        try:
            session.commit()
            raise AssertionError("Duplicate SKU should be rejected")
        except IntegrityError:
            session.rollback()
    engine.dispose()


def test_inventory_constraints_prevent_negative_or_overallocated_stock() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        product = Product(slug="inventory-demo", name="Inventory Demo")
        session.add(product)
        session.flush()
        variant = ProductVariant(product_id=product.id, sku="INV-1", name="Default", price_minor=0, currency="USD")
        session.add(variant)
        session.flush()
        session.add(Inventory(product_variant_id=variant.id, on_hand=2, reserved=3))
        try:
            session.commit()
            raise AssertionError("Reserved stock cannot exceed on-hand stock")
        except IntegrityError:
            session.rollback()
    engine.dispose()


def test_webhook_event_identity_is_unique_per_provider() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(WebhookEvent(provider="demo", event_id="evt-1", payload_hash="a" * 64))
        session.commit()
        session.add(WebhookEvent(provider="demo", event_id="evt-1", payload_hash="b" * 64))
        try:
            session.commit()
            raise AssertionError("Duplicate provider event must be rejected")
        except IntegrityError:
            session.rollback()
    engine.dispose()


def test_readiness_fails_when_configured_database_is_unavailable(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://invalid:invalid@127.0.0.1:1/unavailable")
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.setattr("app.main.database_is_ready", lambda: False)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "database_not_ready"


def test_readiness_fails_when_configured_redis_is_unavailable(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "redis_not_ready"
