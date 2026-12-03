"""Historial de órdenes de la sesión."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Order, Product, Warehouse
from app.schemas import OrderItemOut, OrderOut
from app.services.errors import NotFoundError


def to_order_out(db: Session, order: Order) -> OrderOut:
    info = {
        pid: (image, category)
        for pid, image, category in db.execute(
            select(Product.product_id, Product.image_url, Product.category).where(
                Product.product_id.in_([i.product_id for i in order.items])
            )
        )
    }
    warehouse = db.get(Warehouse, order.pickup_warehouse_id) if order.pickup_warehouse_id else None
    return OrderOut(
        order_number=order.order_number,
        status=order.status,
        created_at=order.created_at,
        customer_name=order.customer_name,
        customer_email=order.customer_email,
        delivery_method=order.delivery_method,
        shipping_address=order.shipping_address,
        shipping_city=order.shipping_city,
        pickup_warehouse=f"{warehouse.name} ({warehouse.city})" if warehouse else None,
        payment_method=order.payment_method,
        items=[
            OrderItemOut(
                product_id=i.product_id,
                product_name=i.product_name,
                unit_price=float(i.unit_price),
                quantity=i.quantity,
                line_total=float(i.line_total),
                image_url=info.get(i.product_id, (None, None))[0],
                category=info.get(i.product_id, (None, None))[1],
            )
            for i in order.items
        ],
        subtotal=float(order.subtotal),
        shipping_cost=float(order.shipping_cost),
        total=float(order.total),
        currency=order.currency,
    )


def list_orders(db: Session, session_id: str) -> list[OrderOut]:
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.session_id == session_id)
        .order_by(Order.created_at.desc(), Order.id.desc())
    ).all()
    return [to_order_out(db, o) for o in orders]


def get_order(db: Session, session_id: str, order_number: str) -> OrderOut:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.order_number == order_number.upper(), Order.session_id == session_id)
    )
    if order is None:
        raise NotFoundError(f"No encontramos la orden {order_number}", order_number=order_number)
    return to_order_out(db, order)
