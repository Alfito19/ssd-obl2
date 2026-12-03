"""Carrito por sesión anónima.

Agregar al carrito NO reserva stock (como en la mayoría de los e-commerce): se valida
contra el stock actual al agregar y se vuelve a validar, con bloqueo, en el checkout.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Cart, CartItem, Product
from app.schemas import CartLine, CartOut
from app.services.catalog import available_by_product, get_summaries
from app.services.errors import (
    InsufficientStockError,
    InvalidRequestError,
    NotFoundError,
    ProductUnavailableError,
)

MAX_QTY_PER_ITEM = 99


def _get_cart(db: Session, session_id: str, create: bool = True) -> Cart | None:
    cart = db.scalar(
        select(Cart).options(selectinload(Cart.items)).where(Cart.session_id == session_id)
    )
    if cart is None and create:
        cart = Cart(session_id=session_id)
        db.add(cart)
        db.flush()
    return cart


def _check_product(db: Session, product_id: str) -> tuple[Product, int]:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFoundError(f"No existe un producto con id {product_id}", product_id=product_id)
    if not product.active:
        raise ProductUnavailableError(
            f"{product.name} ya no está a la venta", product_id=product_id
        )
    available = available_by_product(db, [product_id]).get(product_id, 0)
    if available <= 0:
        raise ProductUnavailableError(
            f"{product.name} no tiene stock disponible en este momento",
            product_id=product_id,
            available_qty=0,
        )
    return product, available


def _check_quantity(product: Product, quantity: int, available: int) -> None:
    if quantity > available:
        raise InsufficientStockError(
            f"Solo hay {available} unidad(es) disponibles de {product.name}",
            product_id=product.product_id,
            requested_qty=quantity,
            available_qty=available,
        )


def get_cart(db: Session, session_id: str) -> CartOut:
    cart = _get_cart(db, session_id, create=False)
    if cart is None or not cart.items:
        return CartOut(items=[], item_count=0, subtotal=0)

    summaries = {s.product_id: s for s in get_summaries(db, [i.product_id for i in cart.items])}
    lines: list[CartLine] = []
    subtotal = Decimal("0")
    for item in cart.items:
        product = summaries[item.product_id]
        issue = None
        if not product.active:
            issue = "Este producto ya no está a la venta"
        elif product.available_qty == 0:
            issue = "Sin stock en este momento"
        elif item.quantity > product.available_qty:
            issue = f"Solo quedan {product.available_qty} unidad(es)"
        line_total = Decimal(str(product.price)) * item.quantity
        subtotal += line_total
        lines.append(
            CartLine(product=product, quantity=item.quantity, line_total=float(line_total), issue=issue)
        )
    return CartOut(
        items=lines,
        item_count=sum(line.quantity for line in lines),
        subtotal=float(subtotal),
        has_issues=any(line.issue for line in lines),
    )


def add_item(db: Session, session_id: str, product_id: str, quantity: int = 1) -> CartOut:
    """Suma `quantity` a lo que ya hubiera de ese producto en el carrito."""
    product, available = _check_product(db, product_id)
    cart = _get_cart(db, session_id)
    item = next((i for i in cart.items if i.product_id == product_id), None)
    new_qty = (item.quantity if item else 0) + quantity
    if new_qty > MAX_QTY_PER_ITEM:
        raise InvalidRequestError(f"El máximo por producto es {MAX_QTY_PER_ITEM} unidades")
    _check_quantity(product, new_qty, available)
    if item:
        item.quantity = new_qty
    else:
        cart.items.append(CartItem(product_id=product_id, quantity=new_qty))
    db.commit()
    return get_cart(db, session_id)


def set_item_quantity(db: Session, session_id: str, product_id: str, quantity: int) -> CartOut:
    """Fija la cantidad exacta. 0 quita el producto."""
    cart = _get_cart(db, session_id)
    item = next((i for i in cart.items if i.product_id == product_id), None)
    if item is None:
        raise NotFoundError("Ese producto no está en el carrito", product_id=product_id)
    if quantity <= 0:
        cart.items.remove(item)
    else:
        product, available = _check_product(db, product_id)
        _check_quantity(product, quantity, available)
        item.quantity = quantity
    db.commit()
    return get_cart(db, session_id)


def remove_item(db: Session, session_id: str, product_id: str) -> CartOut:
    return set_item_quantity(db, session_id, product_id, 0)


def clear_cart(db: Session, session_id: str) -> CartOut:
    cart = _get_cart(db, session_id, create=False)
    if cart:
        cart.items.clear()
        db.commit()
    return get_cart(db, session_id)
