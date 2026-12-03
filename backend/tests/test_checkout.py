import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.db.models import Inventory
from app.main import app
from tests.helpers import CHECKOUT_SHIPPING, new_session, product_with_stock, total_stock


@pytest.fixture
def client():
    return TestClient(app)


def _order_headers(session: dict) -> dict:
    return {**session, "Idempotency-Key": str(uuid.uuid4())}


def test_successful_purchase_updates_state(client, db):
    session = new_session()
    pid, _ = product_with_stock(db, minimum=5, skip=10)
    before = total_stock(db, pid)
    client.post("/api/cart/items", json={"product_id": pid, "quantity": 2}, headers=session)

    summary = client.get("/api/checkout/summary", headers=session).json()
    assert summary["can_checkout"] is True

    response = client.post("/api/orders", json=CHECKOUT_SHIPPING, headers=_order_headers(session))
    assert response.status_code == 201
    order = response.json()
    assert order["order_number"].startswith("MN-ORD-")
    assert order["total"] == pytest.approx(order["subtotal"] + order["shipping_cost"])
    assert order["total"] == pytest.approx(summary["total"])

    # RF-15: el stock bajó, el carrito quedó vacío y la orden está en el historial
    assert total_stock(db, pid) == before - 2
    assert client.get("/api/cart", headers=session).json()["item_count"] == 0
    history = client.get("/api/orders", headers=session).json()
    assert [o["order_number"] for o in history] == [order["order_number"]]


def test_double_submit_creates_a_single_order(client, db):
    session = new_session()
    pid, _ = product_with_stock(db, minimum=5, skip=11)
    before = total_stock(db, pid)
    client.post("/api/cart/items", json={"product_id": pid}, headers=session)
    headers = _order_headers(session)

    first = client.post("/api/orders", json=CHECKOUT_SHIPPING, headers=headers).json()
    second = client.post("/api/orders", json=CHECKOUT_SHIPPING, headers=headers).json()

    assert first["order_number"] == second["order_number"]
    assert total_stock(db, pid) == before - 1
    assert len(client.get("/api/orders", headers=session).json()) == 1


def test_empty_cart_cannot_checkout(client):
    session = new_session()
    response = client.post("/api/orders", json=CHECKOUT_SHIPPING, headers=_order_headers(session))
    assert response.status_code == 409
    assert response.json()["error"] == "empty_cart"


def test_stock_changed_after_adding_to_cart(client, db):
    """El stock baja entre que se agrega al carrito y se confirma: la compra se rechaza
    y no queda nada a medias (ni stock descontado ni orden creada)."""
    session = new_session()
    pid, _ = product_with_stock(db, minimum=5, skip=12)
    client.post("/api/cart/items", json={"product_id": pid, "quantity": 3}, headers=session)

    db.execute(
        update(Inventory)
        .where(Inventory.product_id == pid)
        .values(available_qty=0, on_hand_qty=Inventory.reserved_qty)
    )
    row = db.scalar(select(Inventory).where(Inventory.product_id == pid).limit(1))
    row.available_qty, row.on_hand_qty = 1, row.reserved_qty + 1
    db.commit()

    summary = client.get("/api/checkout/summary", headers=session).json()
    assert summary["can_checkout"] is False and summary["issues"]

    response = client.post("/api/orders", json=CHECKOUT_SHIPPING, headers=_order_headers(session))
    assert response.status_code == 409
    problems = response.json()["details"]["problems"]
    assert problems[0]["available_qty"] == 1 and problems[0]["requested_qty"] == 3

    assert total_stock(db, pid) == 1
    assert client.get("/api/cart", headers=session).json()["item_count"] == 3
    assert client.get("/api/orders", headers=session).json() == []


def test_pickup_requires_stock_in_that_store(client, db):
    session = new_session()
    pid, _ = product_with_stock(db, minimum=5, skip=13)
    rows = db.scalars(select(Inventory).where(Inventory.product_id == pid)).all()
    empty_store = rows[0]
    empty_store.on_hand_qty, empty_store.available_qty = empty_store.reserved_qty, 0
    db.commit()
    client.post("/api/cart/items", json={"product_id": pid}, headers=session)

    body = {
        **CHECKOUT_SHIPPING,
        "delivery_method": "pickup",
        "pickup_warehouse_id": empty_store.warehouse_id,
    }
    response = client.post("/api/orders", json=body, headers=_order_headers(session))
    assert response.status_code == 409

    store_with_stock = next(r.warehouse_id for r in rows if r.available_qty > 0)
    body["pickup_warehouse_id"] = store_with_stock
    order = client.post("/api/orders", json=body, headers=_order_headers(session)).json()
    assert order["shipping_cost"] == 0
    assert order["pickup_warehouse"]


@pytest.mark.parametrize(
    "changes",
    [
        {"customer_email": "no-es-un-email"},
        {"shipping_address": None},
        {"delivery_method": "pickup"},  # sin local
        {"payment_method": "tarjeta_real"},
    ],
)
def test_checkout_validates_input(client, db, changes):
    session = new_session()
    pid, _ = product_with_stock(db)
    client.post("/api/cart/items", json={"product_id": pid}, headers=session)
    response = client.post(
        "/api/orders", json={**CHECKOUT_SHIPPING, **changes}, headers=_order_headers(session)
    )
    assert response.status_code == 422
    assert response.json()["message"]


def test_orders_are_private_to_the_session(client, db):
    session = new_session()
    pid, _ = product_with_stock(db, minimum=5, skip=14)
    client.post("/api/cart/items", json={"product_id": pid}, headers=session)
    order = client.post("/api/orders", json=CHECKOUT_SHIPPING, headers=_order_headers(session)).json()

    assert client.get(f"/api/orders/{order['order_number']}", headers=session).status_code == 200
    assert client.get(f"/api/orders/{order['order_number']}", headers=new_session()).status_code == 404
