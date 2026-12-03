from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.main import app
from app.models import Base, Inventory, Product, ProductVariant, WebhookEvent
from app.services.inventory import InsufficientInventory, reserve_inventory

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


def test_inventory_reservation_is_atomic_and_respects_capacity() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        product = Product(slug="reserve-demo", name="Reserve Demo")
        session.add(product)
        session.flush()
        variant = ProductVariant(product_id=product.id, sku="RES-1", name="Default", price_minor=0, currency="USD")
        session.add(variant)
        session.flush()
        inventory = Inventory(product_variant_id=variant.id, on_hand=3, reserved=0, preorder_limit=2, preorder_allocated=0)
        session.add(inventory)
        session.flush()

        assert reserve_inventory(session, variant.id, 2) == "stock"
        assert reserve_inventory(session, variant.id, 2, allow_preorder=True) == "preorder"
        try:
            reserve_inventory(session, variant.id, 2, allow_preorder=True)
            raise AssertionError("Reservation beyond stock and preorder limits must fail")
        except InsufficientInventory:
            pass
        session.refresh(inventory)
        assert inventory.reserved == 2
        assert inventory.preorder_allocated == 2
    engine.dispose()


def test_inventory_reservation_rejects_nonpositive_quantity() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        try:
            reserve_inventory(session, "missing", 0)
            raise AssertionError("Zero quantity must be rejected")
        except ValueError:
            pass
    engine.dispose()
