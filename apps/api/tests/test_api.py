from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness() -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_is_demo_only() -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["mode"] == "demo"


def test_catalog_cannot_be_purchased() -> None:
    response = client.get("/api/v1/products")
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["purchasable"] is False
    assert item["price"] is None
