import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import inactive_product, product_with_stock


@pytest.fixture
def client():
    return TestClient(app)


def test_list_filters_by_category(client):
    data = client.get("/api/products", params={"category": "Monitors", "page_size": 100}).json()
    assert data["total"] > 0
    assert all(p["category"] == "Monitors" for p in data["items"])


def test_list_respects_max_price_and_stock(client):
    data = client.get(
        "/api/products", params={"max_price": 200, "in_stock": True, "page_size": 100}
    ).json()
    assert data["items"]
    assert all(p["price"] <= 200 and p["available_qty"] > 0 for p in data["items"])


def test_price_sort(client):
    prices = [p["price"] for p in client.get("/api/products", params={"sort": "price_asc"}).json()["items"]]
    assert prices == sorted(prices)


def test_invalid_sort_returns_clear_error(client):
    response = client.get("/api/products", params={"sort": "cualquiera"})
    assert response.status_code == 422
    assert response.json()["error"] == "invalid_request"


def test_inactive_products_are_not_listed(client, db):
    pid = inactive_product(db)
    ids = {p["product_id"] for p in client.get("/api/products", params={"page_size": 100, "q": pid}).json()["items"]}
    assert pid not in ids
    detail = client.get(f"/api/products/{pid}").json()
    assert detail["active"] is False and detail["available_qty"] == 0


def test_product_detail(client, db):
    pid, stock = product_with_stock(db)
    detail = client.get(f"/api/products/{pid}").json()
    assert detail["product_id"] == pid
    assert detail["available_qty"] == stock
    assert detail["specifications"]
    assert len(detail["stock_by_warehouse"]) == 5


def test_unknown_product_returns_404(client):
    response = client.get("/api/products/NO-EXISTE")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"


def test_compare_aligns_values(client, db):
    a, _ = product_with_stock(db)
    b, _ = product_with_stock(db, skip=1)
    data = client.get("/api/products/compare", params={"ids": f"{a},{b}"}).json()
    assert [p["product_id"] for p in data["products"]] == [a, b]
    assert all(len(row["values"]) == 2 for row in data["rows"])


def test_compare_needs_at_least_two(client, db):
    a, _ = product_with_stock(db)
    assert client.get("/api/products/compare", params={"ids": a}).status_code == 422


def test_categories(client):
    categories = client.get("/api/categories").json()
    assert len(categories) == 12
