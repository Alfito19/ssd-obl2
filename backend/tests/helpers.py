"""Helpers para encontrar productos del dataset en un estado dado, sin hardcodear ids."""

import uuid

from sqlalchemy import func, select

from app.db.models import Inventory, Product


def new_session() -> dict[str, str]:
    return {"X-Session-Id": str(uuid.uuid4())}


def _stock_subq():
    return (
        select(Inventory.product_id, func.sum(Inventory.available_qty).label("s"))
        .group_by(Inventory.product_id)
        .subquery()
    )


def product_with_stock(db, minimum: int = 5, skip: int = 0) -> tuple[str, int]:
    s = _stock_subq()
    row = db.execute(
        select(Product.product_id, s.c.s)
        .join(s, s.c.product_id == Product.product_id)
        .where(Product.active.is_(True), s.c.s >= minimum)
        .order_by(Product.product_id)
        .offset(skip)
        .limit(1)
    ).one()
    return row[0], int(row[1])


def product_without_stock(db) -> str:
    s = _stock_subq()
    return db.scalar(
        select(Product.product_id)
        .join(s, s.c.product_id == Product.product_id)
        .where(Product.active.is_(True), s.c.s == 0)
        .order_by(Product.product_id)
        .limit(1)
    )


def inactive_product(db) -> str:
    return db.scalar(select(Product.product_id).where(Product.active.is_(False)).limit(1))


def total_stock(db, product_id: str) -> int:
    db.expire_all()
    return int(
        db.scalar(
            select(func.sum(Inventory.available_qty)).where(Inventory.product_id == product_id)
        )
    )


CHECKOUT_SHIPPING = {
    "customer_name": "Ana Pérez",
    "customer_email": "ana@example.com",
    "delivery_method": "shipping",
    "shipping_address": "Av. Siempre Viva 123",
    "shipping_city": "Montevideo",
    "payment_method": "simulated_card",
}
