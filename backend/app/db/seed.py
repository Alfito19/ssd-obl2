"""Importación del dataset de la cátedra (Excel) a la base.

- Idempotente: si ya hay productos cargados, no hace nada.
- Transforma tipos: fechas seriales de Excel → date/datetime, 1/0 → bool,
  celdas vacías → NULL.
- Recalcula available_qty = on_hand - reserved para que el stock quede consistente
  con la regla que después usa el checkout.
"""

import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Brand,
    Category,
    Inventory,
    Price,
    Product,
    ProductRelation,
    Specification,
    Warehouse,
)

log = logging.getLogger(__name__)


# ------------------------------------------------------------- conversores


def _str(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _num(v: Any) -> float | None:
    return None if v in (None, "") else float(v)


def _int(v: Any) -> int | None:
    return None if v in (None, "") else int(v)


def _bool(v: Any) -> bool:
    return str(v).strip().lower() in {"1", "true", "yes"}


def _datetime(v: Any) -> datetime | None:
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v
    return from_excel(float(v))  # serial de Excel (ej. 46322.54)


def _date(v: Any) -> date | None:
    dt = _datetime(v)
    return dt.date() if dt else None


def stock_status(available: int) -> str:
    """Misma regla para el import y para cuando el checkout descuenta stock."""
    if available <= 0:
        return "Out of stock"
    if available <= 3:
        return "Low stock"
    return "In stock"


# ---------------------------------------------------------------- lectura


def _read_sheet(wb, name: str) -> list[dict[str, Any]]:
    rows = wb[name].iter_rows(values_only=True)
    headers = [str(h).strip() for h in next(rows)]
    return [dict(zip(headers, r)) for r in rows if any(c is not None for c in r)]


# ------------------------------------------------------------------ import


def seed_database(db: Session, dataset_path: str | Path) -> dict[str, int]:
    """Carga el dataset si la base está vacía. Devuelve cuántas filas cargó por tabla."""
    if db.scalar(select(func.count()).select_from(Product)):
        log.info("Dataset ya importado, se omite el seed.")
        return {}

    wb = load_workbook(dataset_path, read_only=True, data_only=True)
    counts: dict[str, int] = {}

    brands = [
        Brand(
            brand_id=r["brand_id"],
            name=r["brand_name"],
            country_of_origin=_str(r["country_of_origin"]),
            positioning=_str(r["positioning"]),
        )
        for r in _read_sheet(wb, "Brands")
    ]
    categories = [
        Category(
            subcategory_id=r["subcategory_id"],
            subcategory_name=r["subcategory_name"],
            category_id=r["category_id"],
            category_name=r["category_name"],
            department=_str(r["department"]),
            sort_order=_int(r["sort_order"]) or 0,
        )
        for r in _read_sheet(wb, "Categories")
    ]
    warehouses = [
        Warehouse(
            warehouse_id=r["warehouse_id"],
            name=r["warehouse_name"],
            city=r["city"],
            department=r["department"],
            country=r["country"],
            pickup_enabled=_bool(r["pickup_enabled"]),
            shipping_enabled=_bool(r["shipping_enabled"]),
        )
        for r in _read_sheet(wb, "Warehouses")
    ]
    db.add_all(brands + categories + warehouses)
    db.flush()  # las FK de products necesitan brands

    products = [
        Product(
            product_id=r["product_id"],
            sku=r["sku"],
            name=r["name"],
            brand_id=r["brand_id"],
            category=r["category"],
            subcategory=r["subcategory"],
            short_description=r["short_description"] or "",
            description=r["description"] or "",
            recommended_for=_str(r["recommended_for"]),
            not_recommended_for=_str(r["not_recommended_for"]),
            key_features=_str(r["key_features"]),
            tags=_str(r["tags"]),
            color=_str(r["color"]),
            weight_kg=_num(r["weight_kg"]),
            width_cm=_num(r["width_cm"]),
            height_cm=_num(r["height_cm"]),
            depth_cm=_num(r["depth_cm"]),
            warranty_months=_int(r["warranty_months"]),
            return_days=_int(r["return_days"]),
            rating=_num(r["rating"]),
            review_count=_int(r["review_count"]),
            launch_date=_date(r["launch_date"]),
            active=_bool(r["active"]),
            image_url=_str(r["image_url"]),
        )
        for r in _read_sheet(wb, "Products")
    ]
    db.add_all(products)
    db.flush()
    product_ids = {p.product_id for p in products}

    db.add_all(
        Price(
            product_id=r["product_id"],
            currency=r["currency"] or "USD",
            list_price=r["list_price"],
            current_price=r["current_price"],
            discount_percent=_num(r["discount_percent"]) or 0,
            tax_included=_bool(r["tax_included"]),
            price_updated_at=_datetime(r["price_updated_at"]),
        )
        for r in _read_sheet(wb, "Pricing")
        if r["product_id"] in product_ids
    )

    db.add_all(
        Specification(
            product_id=r["product_id"],
            attribute_group=r["attribute_group"],
            attribute_name=r["attribute_name"],
            value_text=_str(r["value_text"]),
            value_number=_num(r["value_number"]),
            unit=_str(r["unit"]),
        )
        for r in _read_sheet(wb, "Specifications")
        if r["product_id"] in product_ids
    )

    inventory = []
    for r in _read_sheet(wb, "Inventory"):
        if r["product_id"] not in product_ids:
            continue
        on_hand, reserved = _int(r["on_hand_qty"]) or 0, _int(r["reserved_qty"]) or 0
        available = max(on_hand - reserved, 0)
        inventory.append(
            Inventory(
                product_id=r["product_id"],
                warehouse_id=r["warehouse_id"],
                on_hand_qty=on_hand,
                reserved_qty=reserved,
                available_qty=available,
                inventory_status=stock_status(available),
                inventory_updated_at=_datetime(r["inventory_updated_at"]),
            )
        )
    db.add_all(inventory)

    relations = [
        ProductRelation(
            product_id=r["product_id"],
            related_product_id=r["related_product_id"],
            relation_type=r["relation_type"],
            strength=_num(r["strength"]) or 0,
        )
        for r in _read_sheet(wb, "Relations")
        if r["product_id"] in product_ids and r["related_product_id"] in product_ids
    ]
    db.add_all(relations)

    db.commit()
    wb.close()

    for model in (Brand, Category, Warehouse, Product, Price, Specification, Inventory,
                  ProductRelation):
        counts[model.__tablename__] = db.scalar(select(func.count()).select_from(model))
    log.info("Dataset importado: %s", counts)
    return counts
