from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_reports_demo_mode():
    response = client.get("/api/healthz", headers={"host": "shop.zeaz.dev"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "demo_catalog"}
    assert response.headers["x-frame-options"] == "DENY"


def test_catalog_does_not_fabricate_price_or_availability():
    response = client.get("/api/catalog", headers={"host": "shop.zeaz.dev"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "demo_catalog"
    assert payload["checkout_enabled"] is False
    assert payload["customer_data_collection_enabled"] is False
    assert payload["products"][0]["price"] is None
    assert payload["products"][0]["availability"] == "not_confirmed"


def test_unknown_host_is_rejected():
    response = client.get("/api/catalog", headers={"host": "attacker.invalid"})
    assert response.status_code == 400
