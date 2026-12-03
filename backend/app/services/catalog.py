"""Catálogo: listado con filtros, detalle, comparación y stock agregado.

El stock que ve el usuario es la suma de `available_qty` de todos los depósitos.
"""

from dataclasses import dataclass, field

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Brand,
    Inventory,
    Price,
    Product,
    ProductRelation,
    Warehouse,
)
from app.db.seed import stock_status
from app.schemas import (
    CategoryOut,
    ComparisonOut,
    ComparisonRow,
    ProductDetail,
    ProductPage,
    ProductSummary,
    RelatedProduct,
    SpecOut,
    WarehouseOut,
    WarehouseStock,
)
from app.services.errors import InvalidRequestError, NotFoundError

SORTS = {"relevance", "price_asc", "price_desc", "rating", "newest", "discount"}


@dataclass
class ProductFilters:
    q: str | None = None  # búsqueda por palabras (la semántica está en services/search.py)
    category: str | None = None
    subcategory: str | None = None
    brand: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    in_stock_only: bool = False
    product_ids: list[str] | None = None
    include_inactive: bool = False
    exclude_ids: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ helpers


def _split(value: str | None) -> list[str]:
    return [s.strip() for s in (value or "").split(";") if s.strip()]


def stock_subquery():
    return (
        select(Inventory.product_id, func.sum(Inventory.available_qty).label("available"))
        .group_by(Inventory.product_id)
        .subquery()
    )


def available_by_product(db: Session, product_ids: list[str]) -> dict[str, int]:
    rows = db.execute(
        select(Inventory.product_id, func.sum(Inventory.available_qty))
        .where(Inventory.product_id.in_(product_ids))
        .group_by(Inventory.product_id)
    )
    return {pid: int(total or 0) for pid, total in rows}


def to_summary(p: Product, available: int) -> ProductSummary:
    available = available if p.active else 0
    return ProductSummary(
        product_id=p.product_id,
        sku=p.sku,
        name=p.name,
        brand=p.brand.name,
        category=p.category,
        subcategory=p.subcategory,
        short_description=p.short_description,
        price=float(p.price.current_price),
        list_price=float(p.price.list_price),
        discount_percent=p.price.discount_percent,
        currency=p.price.currency,
        rating=p.rating,
        review_count=p.review_count,
        available_qty=available,
        stock_status=stock_status(available) if p.active else "Discontinued",
        image_url=p.image_url,
        active=p.active,
    )


def _format_spec(value_text: str | None, value_number: float | None, unit: str | None) -> str:
    if value_text:
        return value_text
    if value_number is None:
        return "-"
    number = f"{value_number:g}"
    return f"{number} {unit}" if unit else number


def _base_query() -> Select:
    return select(Product).options(selectinload(Product.brand), selectinload(Product.price))


# --------------------------------------------------------------- consultas


def list_products(
    db: Session,
    filters: ProductFilters,
    sort: str = "relevance",
    page: int = 1,
    page_size: int = 24,
) -> ProductPage:
    if sort not in SORTS:
        raise InvalidRequestError(f"Orden no válido: {sort}")
    stmt, available = filtered_query(filters)
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(Product.product_id).subquery()))

    order = {
        "price_asc": [Price.current_price.asc()],
        "price_desc": [Price.current_price.desc()],
        "rating": [Product.rating.desc().nulls_last(), Product.review_count.desc()],
        "newest": [Product.launch_date.desc().nulls_last()],
        "discount": [Price.discount_percent.desc(), Product.rating.desc().nulls_last()],
        # Relevancia por defecto: primero lo que tiene stock, después lo mejor valorado
        "relevance": [(available > 0).desc(), Product.rating.desc().nulls_last()],
    }[sort]
    stmt = stmt.order_by(*order, Product.product_id).offset((page - 1) * page_size).limit(page_size)

    products = db.scalars(stmt).all()
    stock_map = available_by_product(db, [p.product_id for p in products])
    return ProductPage(
        items=[to_summary(p, stock_map.get(p.product_id, 0)) for p in products],
        total=total or 0,
        page=page,
        page_size=page_size,
    )


def filtered_query(filters: ProductFilters):
    """SELECT de productos con los filtros aplicados. Lo reutiliza la búsqueda semántica.
    Devuelve también la expresión de stock disponible para ordenar/filtrar."""
    stock = stock_subquery()
    available = func.coalesce(stock.c.available, 0)

    stmt = (
        _base_query()
        .join(Price)
        .join(Brand)
        .outerjoin(stock, stock.c.product_id == Product.product_id)
    )
    conditions = []
    if not filters.include_inactive:
        conditions.append(Product.active.is_(True))
    if filters.category:
        conditions.append(func.lower(Product.category) == filters.category.lower())
    if filters.subcategory:
        conditions.append(func.lower(Product.subcategory) == filters.subcategory.lower())
    if filters.brand:
        conditions.append(func.lower(Brand.name) == filters.brand.lower())
    if filters.min_price is not None:
        conditions.append(Price.current_price >= filters.min_price)
    if filters.max_price is not None:
        conditions.append(Price.current_price <= filters.max_price)
    if filters.in_stock_only:
        conditions.append(available > 0)
    if filters.product_ids is not None:
        conditions.append(Product.product_id.in_(filters.product_ids))
    if filters.exclude_ids:
        conditions.append(Product.product_id.not_in(filters.exclude_ids))
    if filters.q:
        for word in filters.q.split():
            pattern = f"%{word}%"
            conditions.append(
                or_(
                    Product.name.ilike(pattern),
                    Brand.name.ilike(pattern),
                    Product.category.ilike(pattern),
                    Product.tags.ilike(pattern),
                    Product.short_description.ilike(pattern),
                )
            )
    if conditions:
        stmt = stmt.where(and_(*conditions))
    return stmt, available


def get_summaries(db: Session, product_ids: list[str]) -> list[ProductSummary]:
    """Resúmenes en el mismo orden que los ids recibidos (ignora ids inexistentes)."""
    products = {
        p.product_id: p
        for p in db.scalars(_base_query().where(Product.product_id.in_(product_ids)))
    }
    stock_map = available_by_product(db, list(products))
    return [
        to_summary(products[pid], stock_map.get(pid, 0)) for pid in product_ids if pid in products
    ]


def get_highlights(db: Session, product_ids: list[str]) -> dict[str, dict[str, list[str]]]:
    """Datos de 'para quién es' cada producto: los usa el asistente para explicar
    por qué recomienda algo (RF-04) sin tener que pedir la ficha completa."""
    rows = db.execute(
        select(
            Product.product_id,
            Product.recommended_for,
            Product.not_recommended_for,
            Product.key_features,
        ).where(Product.product_id.in_(product_ids))
    )
    return {
        pid: {
            "recommended_for": _split(rec),
            "not_recommended_for": _split(not_rec),
            "key_features": _split(features),
        }
        for pid, rec, not_rec, features in rows
    }


def get_product(db: Session, product_id: str) -> ProductDetail:
    product = db.scalar(
        _base_query()
        .options(
            selectinload(Product.specifications),
            selectinload(Product.inventory).selectinload(Inventory.warehouse),
        )
        .where(Product.product_id == product_id)
    )
    if product is None:
        raise NotFoundError(f"No existe un producto con id {product_id}", product_id=product_id)

    available = sum(i.available_qty for i in product.inventory)
    summary = to_summary(product, available)

    relations = db.execute(
        select(ProductRelation.relation_type, ProductRelation.related_product_id)
        .join(Product, Product.product_id == ProductRelation.related_product_id)
        .where(ProductRelation.product_id == product_id, Product.active.is_(True))
        .order_by(ProductRelation.strength.desc())
    ).all()
    related_summaries = {s.product_id: s for s in get_summaries(db, [r[1] for r in relations])}

    dims = None
    if product.width_cm and product.height_cm and product.depth_cm:
        dims = f"{product.width_cm:g} x {product.height_cm:g} x {product.depth_cm:g}"

    return ProductDetail(
        **summary.model_dump(),
        description=product.description,
        recommended_for=_split(product.recommended_for),
        not_recommended_for=_split(product.not_recommended_for),
        key_features=_split(product.key_features),
        tags=_split(product.tags),
        color=product.color,
        warranty_months=product.warranty_months,
        return_days=product.return_days,
        weight_kg=product.weight_kg,
        dimensions_cm=dims,
        launch_date=product.launch_date,
        specifications=[
            SpecOut(
                group=s.attribute_group,
                name=s.attribute_name,
                value=_format_spec(s.value_text, s.value_number, s.unit),
            )
            for s in product.specifications
        ],
        stock_by_warehouse=[
            WarehouseStock(
                warehouse_id=i.warehouse_id,
                name=i.warehouse.name,
                city=i.warehouse.city,
                available_qty=i.available_qty if product.active else 0,
                pickup_enabled=i.warehouse.pickup_enabled,
            )
            for i in sorted(product.inventory, key=lambda i: i.warehouse_id)
        ],
        related=[
            RelatedProduct(relation_type=rtype, product=related_summaries[rid])
            for rtype, rid in relations
            if rid in related_summaries
        ],
    )


def compare_products(db: Session, product_ids: list[str]) -> ComparisonOut:
    ids = list(dict.fromkeys(product_ids))  # sin duplicados, mantiene el orden
    if not 2 <= len(ids) <= 4:
        raise InvalidRequestError("Se pueden comparar entre 2 y 4 productos")
    details = []
    for pid in ids:
        details.append(get_product(db, pid))  # lanza NotFoundError si alguno no existe

    def row(attribute: str, group: str, values: list) -> ComparisonRow:
        return ComparisonRow(attribute=attribute, group=group, values=values)

    rows = [
        row("Precio", "General", [f"{d.currency} {d.price:,.2f}" for d in details]),
        row("Marca", "General", [d.brand for d in details]),
        row("Rating", "General",
            [f"{d.rating} ({d.review_count} reseñas)" if d.rating else None for d in details]),
        row("Stock disponible", "General", [str(d.available_qty) for d in details]),
        row("Garantía", "General",
            [f"{d.warranty_months} meses" if d.warranty_months else None for d in details]),
        row("Devolución", "General",
            [f"{d.return_days} días" if d.return_days else None for d in details]),
        row("Recomendado para", "Uso", [", ".join(d.recommended_for) or None for d in details]),
        row("No recomendado para", "Uso",
            [", ".join(d.not_recommended_for) or None for d in details]),
    ]
    # Unión de specs de todos los productos, en orden de aparición
    spec_keys: dict[tuple[str, str], None] = {}
    for d in details:
        for s in d.specifications:
            spec_keys.setdefault((s.group, s.name))
    for group, name in spec_keys:
        values = []
        for d in details:
            match = next((s.value for s in d.specifications if (s.group, s.name) == (group, name)), None)
            values.append(match)
        rows.append(row(name, group, values))

    return ComparisonOut(products=[ProductSummary(**d.model_dump()) for d in details], rows=rows)


def list_categories(db: Session) -> list[CategoryOut]:
    rows = db.execute(
        select(Product.category, Product.subcategory, func.count())
        .where(Product.active.is_(True))
        .group_by(Product.category, Product.subcategory)
        .order_by(Product.category, Product.subcategory)
    ).all()
    result: dict[str, CategoryOut] = {}
    for category, subcategory, count in rows:
        out = result.setdefault(
            category, CategoryOut(category=category, subcategories=[], product_count=0)
        )
        out.subcategories.append(subcategory)
        out.product_count += count
    return list(result.values())


def list_brands(db: Session) -> list[str]:
    return list(db.scalars(select(Brand.name).order_by(Brand.name)))


def list_warehouses(db: Session) -> list[WarehouseOut]:
    return [
        WarehouseOut(
            warehouse_id=w.warehouse_id,
            name=w.name,
            city=w.city,
            department=w.department,
            pickup_enabled=w.pickup_enabled,
        )
        for w in db.scalars(select(Warehouse).order_by(Warehouse.warehouse_id))
    ]
