from datetime import date

from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.models import Inventory, Price, Product, ProductRelation, Warehouse
from app.db.seed import seed_database, stock_status


def _count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


def test_dataset_counts(db):
    assert _count(db, Product) == 360
    assert _count(db, Price) == 360
    assert _count(db, Warehouse) == 5
    assert _count(db, Inventory) == 1800  # 360 productos x 5 depósitos
    assert _count(db, ProductRelation) > 0


def test_inactive_products_are_flagged(db):
    assert _count(db, Product, Product.active.is_(False)) == 17


def test_seed_is_idempotent(db):
    assert seed_database(db, get_settings().dataset_path) == {}
    assert _count(db, Product) == 360


def test_excel_dates_are_converted(db):
    product = db.get(Product, "MN-MON-0001")
    assert isinstance(product.launch_date, date)
    assert product.launch_date.year >= 2020


def test_inventory_is_consistent(db):
    inconsistent = _count(
        db,
        Inventory,
        Inventory.available_qty != Inventory.on_hand_qty - Inventory.reserved_qty,
        Inventory.on_hand_qty >= Inventory.reserved_qty,
    )
    assert inconsistent == 0
    assert _count(db, Inventory, Inventory.available_qty < 0) == 0


def test_every_product_has_a_price(db):
    missing = db.scalar(
        select(func.count()).select_from(Product).outerjoin(Price).where(Price.product_id.is_(None))
    )
    assert missing == 0


def test_stock_status_rule():
    assert stock_status(0) == "Out of stock"
    assert stock_status(2) == "Low stock"
    assert stock_status(10) == "In stock"
