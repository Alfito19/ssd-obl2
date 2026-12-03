from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.models import ProductEmbedding
from app.main import app
from app.services.catalog import ProductFilters
from app.services.embeddings import build_product_index, set_embedder
from app.services.search import search_products


def test_all_products_are_indexed(db):
    assert db.scalar(select(func.count()).select_from(ProductEmbedding)) == 360


def test_index_is_idempotent(db, fake_embedder):
    calls = fake_embedder.calls
    assert build_product_index(db, fake_embedder) == 0  # nada cambió → no re-embebe
    assert fake_embedder.calls == calls


def test_semantic_search_finds_relevant_category(db):
    result = search_products(db, "monitor display 4K for programming", limit=5)
    assert result.mode == "hybrid"
    assert result.items
    assert all(hit.product.category == "Monitors" for hit in result.items)


def test_search_respects_structured_filters(db):
    filters = ProductFilters(category="Headphones", max_price=200, in_stock_only=True)
    result = search_products(db, "comfortable headphones for video calls", filters, limit=10)
    assert result.items
    for hit in result.items:
        assert hit.product.category == "Headphones"
        assert hit.product.price <= 200
        assert hit.product.available_qty > 0


def test_exact_name_ranks_first(db):
    name = "Flux Vision 24 QHD IPS"
    result = search_products(db, name, limit=3)
    assert result.items[0].product.name == name
    assert "keyword" in result.items[0].matched_by


def test_falls_back_to_keywords_without_embeddings(db, fake_embedder):
    set_embedder(None)  # sin key → get_embedder() devuelve None
    try:
        result = search_products(db, "monitor", limit=5)
        assert result.mode == "keyword"
        assert result.items and all("semantic" not in h.matched_by for h in result.items)
    finally:
        set_embedder(fake_embedder)


def test_search_endpoint():
    response = TestClient(app).get("/api/search", params={"q": "wireless mouse", "limit": 4})
    assert response.status_code == 200
    assert len(response.json()["items"]) <= 4


def test_search_endpoint_validates_query():
    assert TestClient(app).get("/api/search", params={"q": "a"}).status_code == 422
