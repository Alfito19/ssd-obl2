"""Tools del asistente: las capacidades que la aplicación pone a disposición del modelo.

Cada tool es una función fina sobre los services (misma lógica y validaciones que usa la
API). El modelo solo PROPONE la llamada; la aplicación valida los argumentos y la ejecuta.

Permisos (least privilege):
  - read:       consultan catálogo, stock, precios, carrito, órdenes. Libres.
  - cart_write: modifican el carrito. Permitidas: son reversibles y el usuario ve el carrito.
  - (no existe) crear/confirmar órdenes: solo desde la UI con confirmación explícita (RF-12).
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.schemas import ProductSummary
from app.services import cart as cart_service
from app.services import catalog, orders
from app.services import search as search_service

CATEGORIES = [
    "Monitors", "Laptops", "Headphones", "Keyboards", "Mice", "Webcams",
    "Docking Stations", "External Storage", "Routers", "Speakers", "Printers", "Tablets",
]
RELATION_TYPES = ["alternative_to", "accessory_for", "often_bought_with"]
FINAL_TOOL = "respond_to_user"


@dataclass
class ToolContext:
    db: Session
    session_id: str
    seen_products: set[str] = field(default_factory=set)  # para el guardrail de grounding
    known_amounts: set[float] = field(default_factory=set)  # precios/totales que vio el modelo
    cart_changed: bool = False


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[ToolContext, dict[str, Any]], dict[str, Any]]
    permission: Literal["read", "cart_write", "final"]


# ------------------------------------------------------------------ helpers


def _compact(ctx: ToolContext, p: ProductSummary, **extra) -> dict[str, Any]:
    """Versión resumida de un producto para el contexto del LLM (menos tokens = menos ruido)."""
    ctx.seen_products.add(p.product_id)
    ctx.known_amounts.update({round(p.price, 2), round(p.list_price, 2)})
    data = {
        "product_id": p.product_id,
        "name": p.name,
        "brand": p.brand,
        "category": f"{p.category} > {p.subcategory}",
        "price_usd": p.price,
        "available_qty": p.available_qty,
        "stock_status": p.stock_status,
        "rating": p.rating,
        "review_count": p.review_count,
        "short_description": p.short_description,
    }
    if p.discount_percent:
        data["list_price_usd"] = p.list_price
        data["discount_percent"] = p.discount_percent
    if not p.active:
        data["discontinued"] = True
    data.update({k: v for k, v in extra.items() if v not in (None, [], "")})
    return data


def _cart_view(ctx: ToolContext) -> dict[str, Any]:
    cart = cart_service.get_cart(ctx.db, ctx.session_id)
    ctx.known_amounts.add(round(cart.subtotal, 2))
    lines = []
    for line in cart.items:
        ctx.seen_products.add(line.product.product_id)
        ctx.known_amounts.update({round(line.product.price, 2), round(line.line_total, 2)})
        lines.append(
            {
                "product_id": line.product.product_id,
                "name": line.product.name,
                "unit_price_usd": line.product.price,
                "quantity": line.quantity,
                "line_total_usd": line.line_total,
                "issue": line.issue,
            }
        )
    return {"items": lines, "item_count": cart.item_count, "subtotal_usd": cart.subtotal}


# ------------------------------------------------------------------ handlers


def search_products(ctx: ToolContext, args: dict) -> dict:
    filters = catalog.ProductFilters(
        category=args.get("category"),
        brand=args.get("brand"),
        min_price=args.get("min_price"),
        max_price=args.get("max_price"),
        # Default False: si se ocultaran los productos sin stock, el modelo concluiría que un
        # producto puntual "no existe" cuando en realidad está agotado (hallado por las evals).
        in_stock_only=args.get("in_stock_only", False),
    )
    limit = max(1, min(int(args.get("limit", 6)), 10))
    result = search_service.search_products(ctx.db, args["query"], filters, limit=limit)
    highlights = catalog.get_highlights(ctx.db, [h.product.product_id for h in result.items])
    items = [
        _compact(ctx, h.product, similarity=h.similarity, **highlights.get(h.product.product_id, {}))
        for h in result.items
    ]
    response: dict[str, Any] = {"results": items, "count": len(items)}
    if not items:
        response["note"] = "Sin resultados con esos filtros. Probá relajar filtros o reformular."
    elif result.mode == "keyword":
        response["note"] = "Búsqueda semántica no disponible: resultados solo por palabras clave."
    return response


def get_product_details(ctx: ToolContext, args: dict) -> dict:
    d = catalog.get_product(ctx.db, args["product_id"])
    summary = ProductSummary(**d.model_dump())
    return _compact(
        ctx,
        summary,
        description=d.description,
        recommended_for=d.recommended_for,
        not_recommended_for=d.not_recommended_for,
        key_features=d.key_features,
        color=d.color,
        warranty_months=d.warranty_months,
        return_days=d.return_days,
        weight_kg=d.weight_kg,
        dimensions_cm=d.dimensions_cm,
        specifications=[f"{s.name}: {s.value}" for s in d.specifications],
        stock_by_store=[
            {"store": w.name, "city": w.city, "available_qty": w.available_qty} for w in d.stock_by_warehouse
        ],
    )


def check_availability(ctx: ToolContext, args: dict) -> dict:
    d = catalog.get_product(ctx.db, args["product_id"])
    quantity = int(args.get("quantity", 1))
    ctx.seen_products.add(d.product_id)
    ctx.known_amounts.update({round(d.price, 2), round(d.price * quantity, 2)})
    return {
        "product_id": d.product_id,
        "name": d.name,
        "active": d.active,
        "current_price_usd": d.price,
        "list_price_usd": d.list_price,
        "discount_percent": d.discount_percent,
        "available_qty": d.available_qty,
        "requested_qty": quantity,
        "can_fulfill": d.active and d.available_qty >= quantity,
        "stock_by_store": [
            {"store": w.name, "city": w.city, "available_qty": w.available_qty}
            for w in d.stock_by_warehouse
        ],
    }


def compare_products(ctx: ToolContext, args: dict) -> dict:
    comparison = catalog.compare_products(ctx.db, args["product_ids"])
    for p in comparison.products:
        _compact(ctx, p)
    return {
        "products": [f"{p.product_id}: {p.name}" for p in comparison.products],
        "rows": [
            {"attribute": r.attribute, "values": r.values}
            for r in comparison.rows
            if any(v not in (None, "-") for v in r.values)
        ],
        "note": "La UI mostrará la tabla completa si respondés con display='comparison'.",
    }


def get_related_products(ctx: ToolContext, args: dict) -> dict:
    d = catalog.get_product(ctx.db, args["product_id"])
    relation = args["relation_type"]
    limit = max(1, min(int(args.get("limit", 4)), 8))
    related = [r.product for r in d.related if r.relation_type == relation][:limit]
    return {
        "product": f"{d.product_id}: {d.name}",
        "relation_type": relation,
        "results": [_compact(ctx, p) for p in related],
    }


def view_cart(ctx: ToolContext, args: dict) -> dict:
    return _cart_view(ctx)


def add_to_cart(ctx: ToolContext, args: dict) -> dict:
    cart_service.add_item(ctx.db, ctx.session_id, args["product_id"], int(args.get("quantity", 1)))
    ctx.cart_changed = True
    return {"status": "added", "cart": _cart_view(ctx)}


def update_cart_item(ctx: ToolContext, args: dict) -> dict:
    cart_service.set_item_quantity(ctx.db, ctx.session_id, args["product_id"], int(args["quantity"]))
    ctx.cart_changed = True
    return {"status": "updated", "cart": _cart_view(ctx)}


def list_my_orders(ctx: ToolContext, args: dict) -> dict:
    result = []
    for o in orders.list_orders(ctx.db, ctx.session_id)[:5]:
        ctx.known_amounts.add(round(o.total, 2))
        result.append(
            {
                "order_number": o.order_number,
                "date": o.created_at.isoformat(timespec="minutes"),
                "status": o.status,
                "total_usd": o.total,
                "items": [f"{i.quantity} x {i.product_name}" for i in o.items],
                "delivery": o.pickup_warehouse or f"Envío a {o.shipping_city}",
            }
        )
    return {"orders": result, "count": len(result)}


# --------------------------------------------------------------- registro

_PRODUCT_ID = {"type": "string", "description": "product_id exacto devuelto por otra tool (ej. MN-MON-0001)"}

TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        Tool(
            name="search_products",
            description=(
                "Busca productos del catálogo a partir de una necesidad en lenguaje natural "
                "(búsqueda semántica + palabras clave) con filtros opcionales. Usala para "
                "descubrir candidatos. Los productos están cargados en inglés: escribí `query` "
                "describiendo la necesidad, idealmente en inglés con términos técnicos "
                "(ej. 'comfortable headset with microphone for video calls')."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Necesidad o características buscadas"},
                    "category": {"type": "string", "enum": CATEGORIES},
                    "brand": {"type": "string"},
                    "min_price": {"type": "number", "description": "USD"},
                    "max_price": {"type": "number", "description": "USD, presupuesto máximo"},
                    "in_stock_only": {
                        "type": "boolean",
                        "description": "Default false: los resultados incluyen productos agotados (available_qty=0) para poder informar su estado. Usá true solo si querés descartarlos de entrada.",
                    },
                    "limit": {"type": "integer", "description": "1-10, default 6"},
                },
                "required": ["query"],
            },
            handler=search_products,
            permission="read",
        ),
        Tool(
            name="get_product_details",
            description="Ficha completa de un producto: descripción, especificaciones técnicas, garantía, devolución, para quién es y para quién no, stock por local.",
            parameters={"type": "object", "properties": {"product_id": _PRODUCT_ID}, "required": ["product_id"]},
            handler=get_product_details,
            permission="read",
        ),
        Tool(
            name="check_availability",
            description="Precio y stock ACTUALES de un producto (y si alcanza para una cantidad). Usala antes de afirmar precio o disponibilidad.",
            parameters={
                "type": "object",
                "properties": {"product_id": _PRODUCT_ID, "quantity": {"type": "integer", "description": "Default 1"}},
                "required": ["product_id"],
            },
            handler=check_availability,
            permission="read",
        ),
        Tool(
            name="compare_products",
            description="Compara 2 a 4 productos atributo por atributo (precio, garantía, specs).",
            parameters={
                "type": "object",
                "properties": {"product_ids": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 4}},
                "required": ["product_ids"],
            },
            handler=compare_products,
            permission="read",
        ),
        Tool(
            name="get_related_products",
            description=(
                "Productos relacionados con uno dado. relation_type: 'alternative_to' (alternativas "
                "similares, útil si no hay stock), 'accessory_for' (accesorios para ese producto), "
                "'often_bought_with' (se suelen comprar juntos)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "product_id": _PRODUCT_ID,
                    "relation_type": {"type": "string", "enum": RELATION_TYPES},
                    "limit": {"type": "integer"},
                },
                "required": ["product_id", "relation_type"],
            },
            handler=get_related_products,
            permission="read",
        ),
        Tool(
            name="view_cart",
            description="Contenido actual del carrito del usuario, con cantidades y subtotal.",
            parameters={"type": "object", "properties": {}},
            handler=view_cart,
            permission="read",
        ),
        Tool(
            name="add_to_cart",
            description="Agrega un producto al carrito (suma a lo que ya hubiera). Solo cuando el usuario lo pide explícitamente.",
            parameters={
                "type": "object",
                "properties": {"product_id": _PRODUCT_ID, "quantity": {"type": "integer", "description": "Default 1"}},
                "required": ["product_id"],
            },
            handler=add_to_cart,
            permission="cart_write",
        ),
        Tool(
            name="update_cart_item",
            description="Fija la cantidad de un producto que ya está en el carrito. quantity=0 lo quita.",
            parameters={
                "type": "object",
                "properties": {"product_id": _PRODUCT_ID, "quantity": {"type": "integer"}},
                "required": ["product_id", "quantity"],
            },
            handler=update_cart_item,
            permission="cart_write",
        ),
        Tool(
            name="list_my_orders",
            description="Últimas órdenes de compra del usuario (número, fecha, total, productos).",
            parameters={"type": "object", "properties": {}},
            handler=list_my_orders,
            permission="read",
        ),
        Tool(
            name=FINAL_TOOL,
            description=(
                "Respuesta FINAL al usuario. Llamala exactamente una vez por turno, al terminar. "
                "La UI muestra `message` y, según `display`, tarjetas de los productos o una tabla comparativa "
                "con datos tomados de la base."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "Texto para el usuario, en español rioplatense, breve. Puede usar **negrita** y listas."},
                    "display": {"type": "string", "enum": ["none", "products", "comparison"]},
                    "product_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Productos a mostrar (en orden de recomendación, máx. 6). Solo ids devueltos por tools.",
                    },
                    "needs_clarification": {"type": "boolean", "description": "true si estás pidiendo información al usuario antes de recomendar"},
                    "suggested_replies": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "0-4 respuestas cortas que el usuario podría tocar (ej. opciones de la pregunta aclaratoria)",
                    },
                    "suggest_checkout": {"type": "boolean", "description": "true si el usuario quiere finalizar la compra"},
                },
                "required": ["message", "display"],
            },
            handler=lambda ctx, args: {},
            permission="final",
        ),
    ]
}


def tool_schemas() -> list[dict[str, Any]]:
    return [{"name": t.name, "description": t.description, "parameters": t.parameters} for t in TOOLS.values()]
