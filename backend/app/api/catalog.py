from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import (
    CategoryOut,
    ComparisonOut,
    ProductDetail,
    ProductPage,
    SearchResult,
    WarehouseOut,
)
from app.services import catalog
from app.services import search as search_service

router = APIRouter(prefix="/api", tags=["catálogo"])


@router.get("/products", response_model=ProductPage)
def list_products(
    q: str | None = None,
    category: str | None = None,
    subcategory: str | None = None,
    brand: str | None = None,
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    in_stock: bool = False,
    sort: str = "relevance",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
    db: Session = Depends(get_db),
):
    filters = catalog.ProductFilters(
        q=q,
        category=category,
        subcategory=subcategory,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        in_stock_only=in_stock,
    )
    return catalog.list_products(db, filters, sort=sort, page=page, page_size=page_size)


@router.get("/search", response_model=SearchResult)
def search(
    q: str = Query(..., min_length=2, max_length=300),
    category: str | None = None,
    brand: str | None = None,
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    in_stock: bool = False,
    limit: int = Query(default=12, ge=1, le=40),
    db: Session = Depends(get_db),
):
    """Búsqueda en lenguaje natural (híbrida: semántica + palabras)."""
    filters = catalog.ProductFilters(
        category=category, brand=brand, min_price=min_price, max_price=max_price, in_stock_only=in_stock
    )
    return search_service.search_products(db, q, filters, limit=limit)


@router.get("/products/compare", response_model=ComparisonOut)
def compare(ids: str = Query(..., description="ids separados por coma"), db: Session = Depends(get_db)):
    return catalog.compare_products(db, [i.strip() for i in ids.split(",") if i.strip()])


@router.get("/products/{product_id}", response_model=ProductDetail)
def get_product(product_id: str, db: Session = Depends(get_db)):
    return catalog.get_product(db, product_id)


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    return catalog.list_categories(db)


@router.get("/brands", response_model=list[str])
def brands(db: Session = Depends(get_db)):
    return catalog.list_brands(db)


@router.get("/warehouses", response_model=list[WarehouseOut])
def warehouses(db: Session = Depends(get_db)):
    return catalog.list_warehouses(db)
