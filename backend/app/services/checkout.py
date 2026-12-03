"""Checkout: resumen previo y registro de la compra ficticia.

`place_order` es la única operación que modifica el stock y corre en UNA transacción:
  1. bloquea las filas de inventario involucradas (SELECT ... FOR UPDATE)
  2. vuelve a validar stock y estado de cada producto
  3. descuenta stock (del local elegido si es retiro; si es envío, de los depósitos con más stock)
  4. crea la orden con precio "congelado" y vacía el carrito
Si algo falla se hace rollback y no queda nada a medias (RNF-04).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db.models import Cart, Inventory, Order, OrderItem, Product, Warehouse
from app.db.seed import stock_status
from app.schemas import CheckoutRequest, CheckoutSummary, DeliveryMethod
from app.services.cart import _get_cart, get_cart
from app.services.errors import (
    EmptyCartError,
    InsufficientStockError,
    InvalidRequestError,
    ProductUnavailableError,
)
from app.services.orders import to_order_out

# Política de envío ficticia (documentada como dato complementario)
SHIPPING_COST = Decimal("9.90")
FREE_SHIPPING_FROM = Decimal("150.00")


def shipping_cost(delivery_method: DeliveryMethod, subtotal: Decimal) -> Decimal:
    if delivery_method == "pickup" or subtotal >= FREE_SHIPPING_FROM:
        return Decimal("0.00")
    return SHIPPING_COST


def _check_pickup_warehouse(db: Session, warehouse_id: str | None) -> Warehouse:
    warehouse = db.get(Warehouse, warehouse_id) if warehouse_id else None
    if warehouse is None or not warehouse.pickup_enabled:
        raise InvalidRequestError("El local de retiro elegido no es válido")
    return warehouse


def get_summary(
    db: Session,
    session_id: str,
    delivery_method: DeliveryMethod = "shipping",
    pickup_warehouse_id: str | None = None,
) -> CheckoutSummary:
    """Lo que se muestra en la pantalla de confirmación. No modifica nada."""
    cart = get_cart(db, session_id)
    issues = [f"{line.product.name}: {line.issue}" for line in cart.items if line.issue]
    if not cart.items:
        issues.append("El carrito está vacío")

    if delivery_method == "pickup" and pickup_warehouse_id and cart.items:
        warehouse = _check_pickup_warehouse(db, pickup_warehouse_id)
        stock = dict(
            db.execute(
                select(Inventory.product_id, Inventory.available_qty).where(
                    Inventory.warehouse_id == warehouse.warehouse_id,
                    Inventory.product_id.in_([line.product.product_id for line in cart.items]),
                )
            ).all()
        )
        for line in cart.items:
            if not line.issue and stock.get(line.product.product_id, 0) < line.quantity:
                issues.append(
                    f"{line.product.name}: en {warehouse.name} hay "
                    f"{stock.get(line.product.product_id, 0)} unidad(es)"
                )

    subtotal = Decimal(str(cart.subtotal))
    shipping = shipping_cost(delivery_method, subtotal) if cart.items else Decimal("0")
    return CheckoutSummary(
        cart=cart,
        delivery_method=delivery_method,
        shipping_cost=float(shipping),
        total=float(subtotal + shipping),
        can_checkout=not issues,
        issues=issues,
    )


def place_order(db: Session, session_id: str, request: CheckoutRequest, idempotency_key: str):
    # Idempotencia: el mismo "Confirmar" enviado dos veces devuelve la misma orden
    existing = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.idempotency_key == idempotency_key)
    )
    if existing:
        if existing.session_id != session_id:
            raise InvalidRequestError("Clave de idempotencia inválida")
        return to_order_out(db, existing)

    try:
        # Bloquea el carrito: dos "Confirmar" simultáneos de la misma sesión se serializan
        db.execute(select(Cart.id).where(Cart.session_id == session_id).with_for_update())
        cart = _get_cart(db, session_id, create=False)
        if cart is None or not cart.items:
            raise EmptyCartError("El carrito está vacío")

        warehouse = None
        if request.delivery_method == "pickup":
            warehouse = _check_pickup_warehouse(db, request.pickup_warehouse_id)

        product_ids = sorted(i.product_id for i in cart.items)
        products = {
            p.product_id: p
            for p in db.scalars(
                select(Product).options(selectinload(Product.price)).where(
                    Product.product_id.in_(product_ids)
                )
            )
        }
        # Bloqueo en orden determinístico para evitar deadlocks entre compras concurrentes
        inventory_rows = db.scalars(
            select(Inventory)
            .where(Inventory.product_id.in_(product_ids))
            .order_by(Inventory.product_id, Inventory.warehouse_id)
            .with_for_update()
        ).all()

        # 1) Validar TODO antes de tocar nada, para informar todos los problemas juntos
        problems = []
        allocation: dict[str, list[Inventory]] = {}
        for item in cart.items:
            product = products[item.product_id]
            if not product.active:
                raise ProductUnavailableError(
                    f"{product.name} ya no está a la venta", product_id=product.product_id
                )
            rows = [r for r in inventory_rows if r.product_id == item.product_id]
            if warehouse:
                rows = [r for r in rows if r.warehouse_id == warehouse.warehouse_id]
            available = sum(r.available_qty for r in rows)
            if available < item.quantity:
                where = f" en {warehouse.name}" if warehouse else ""
                problems.append(
                    {
                        "product_id": product.product_id,
                        "product_name": product.name,
                        "requested_qty": item.quantity,
                        "available_qty": available,
                        "message": f"{product.name}: pediste {item.quantity}, hay {available}{where}",
                    }
                )
            allocation[item.product_id] = sorted(rows, key=lambda r: -r.available_qty)
        if problems:
            raise InsufficientStockError(
                "No hay stock suficiente para completar la compra", problems=problems
            )

        # 2) Descontar stock
        now = datetime.now()
        for item in cart.items:
            remaining = item.quantity
            for row in allocation[item.product_id]:
                if remaining == 0:
                    break
                take = min(row.available_qty, remaining)
                row.on_hand_qty -= take
                row.available_qty -= take
                row.inventory_status = stock_status(row.available_qty)
                row.inventory_updated_at = now
                remaining -= take

        # 3) Crear la orden con precios congelados
        order_items = []
        subtotal = Decimal("0")
        for item in cart.items:
            product = products[item.product_id]
            unit_price = product.price.current_price
            line_total = unit_price * item.quantity
            subtotal += line_total
            order_items.append(
                OrderItem(
                    product_id=product.product_id,
                    product_name=product.name,
                    unit_price=unit_price,
                    quantity=item.quantity,
                    line_total=line_total,
                )
            )
        shipping = shipping_cost(request.delivery_method, subtotal)
        order = Order(
            order_number="PENDING",
            session_id=session_id,
            idempotency_key=idempotency_key,
            status="confirmed",
            customer_name=request.customer_name.strip(),
            customer_email=request.customer_email,
            customer_phone=request.customer_phone,
            delivery_method=request.delivery_method,
            shipping_address=request.shipping_address if request.delivery_method == "shipping" else None,
            shipping_city=request.shipping_city if request.delivery_method == "shipping" else None,
            pickup_warehouse_id=warehouse.warehouse_id if warehouse else None,
            payment_method=request.payment_method,
            currency="USD",
            subtotal=subtotal,
            shipping_cost=shipping,
            total=subtotal + shipping,
            items=order_items,
        )
        db.add(order)
        db.flush()  # obtiene el id autoincremental
        order.order_number = f"MN-ORD-{order.id:06d}"

        # 4) Vaciar carrito
        cart.items.clear()
        db.commit()
    except IntegrityError:
        # Dos requests con la misma clave al mismo tiempo: gana la primera
        db.rollback()
        existing = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
        if existing:
            return to_order_out(db, existing)
        raise
    except Exception:
        db.rollback()
        raise

    return to_order_out(db, order)
