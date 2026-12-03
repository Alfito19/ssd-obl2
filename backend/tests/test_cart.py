import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import inactive_product, new_session, product_with_stock, product_without_stock


@pytest.fixture
def client():
    return TestClient(app)


def test_add_update_remove(client, db):
    headers = new_session()
    pid, _ = product_with_stock(db, minimum=5)

    cart = client.post("/api/cart/items", json={"product_id": pid, "quantity": 2}, headers=headers).json()
    assert cart["item_count"] == 2
    price = cart["items"][0]["product"]["price"]
    assert cart["subtotal"] == pytest.approx(price * 2)

    cart = client.patch(f"/api/cart/items/{pid}", json={"quantity": 3}, headers=headers).json()
    assert cart["item_count"] == 3

    cart = client.delete(f"/api/cart/items/{pid}", headers=headers).json()
    assert cart["item_count"] == 0 and cart["items"] == []


def test_adding_twice_accumulates(client, db):
    headers = new_session()
    pid, _ = product_with_stock(db, minimum=5)
    client.post("/api/cart/items", json={"product_id": pid}, headers=headers)
    cart = client.post("/api/cart/items", json={"product_id": pid}, headers=headers).json()
    assert len(cart["items"]) == 1 and cart["items"][0]["quantity"] == 2


def test_cannot_exceed_available_stock(client, db):
    headers = new_session()
    pid, stock = product_with_stock(db, minimum=1)
    response = client.post(
        "/api/cart/items", json={"product_id": pid, "quantity": stock + 1}, headers=headers
    )
    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "insufficient_stock"
    assert body["details"]["available_qty"] == stock


def test_out_of_stock_product(client, db):
    response = client.post(
        "/api/cart/items", json={"product_id": product_without_stock(db)}, headers=new_session()
    )
    assert response.status_code == 409
    assert response.json()["error"] == "product_unavailable"


def test_inactive_product(client, db):
    response = client.post(
        "/api/cart/items", json={"product_id": inactive_product(db)}, headers=new_session()
    )
    assert response.status_code == 409


def test_unknown_product(client):
    response = client.post("/api/cart/items", json={"product_id": "NO-EXISTE"}, headers=new_session())
    assert response.status_code == 404


def test_carts_are_isolated_by_session(client, db):
    pid, _ = product_with_stock(db)
    client.post("/api/cart/items", json={"product_id": pid}, headers=new_session())
    assert client.get("/api/cart", headers=new_session()).json()["item_count"] == 0


def test_session_header_is_required_and_validated(client):
    assert client.get("/api/cart").status_code == 422
    assert client.get("/api/cart", headers={"X-Session-Id": "x"}).status_code == 400
