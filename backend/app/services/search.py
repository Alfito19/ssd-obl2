"""Búsqueda híbrida para necesidades en lenguaje natural (RF-02).

Combina dos rankings, siempre dentro de los filtros estructurados (categoría, precio,
stock, marca), con Reciprocal Rank Fusion (RRF):
  - Semántico: similitud coseno entre el embedding de la consulta y el de cada producto
    (pgvector). Encuentra "auriculares para videollamadas" aunque la ficha diga
    "headset ... calls, microphone".
  - Por palabras: coincidencias literales en nombre, marca, categoría y tags. Rescata
    búsquedas exactas que el embedding puede rankear peor ("Flux Vision 24", "USB-C").

Si no hay API key o el servicio de embeddings falla, degrada a búsqueda por palabras
(fallback) en vez de romper.
"""

import logging
import re
import unicodedata

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.db.models import Brand, Product, ProductEmbedding
from app.schemas import SearchHit, SearchResult
from app.services.catalog import ProductFilters, filtered_query, get_summaries
from app.services.embeddings import get_embedder

log = logging.getLogger(__name__)

CANDIDATES = 40
RRF_K = 60
STOPWORDS = {
    "que", "para", "con", "una", "uno", "unos", "unas", "los", "las", "del", "por", "mas",
    "más", "muy", "quiero", "necesito", "busco", "algo", "como", "pero", "sin", "the",
    "and", "for", "with", "hasta", "menos", "dolares", "usd", "precio", "recomendas",
}


def _keywords(query: str) -> list[str]:
    words = re.findall(r"[\w\-+]+", query.lower())
    return [w for w in words if len(w) >= 3 and w not in STOPWORDS and not w.isdigit()][:8]


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def _semantic_ranking(
    db: Session, query: str, filters: ProductFilters
) -> list[tuple[str, float]] | None:
    """[(product_id, similitud coseno)] de mayor a menor. None si no hay embeddings.

    No se aplica un umbral fijo: medido con el modelo real, consultas fuera de tema
    ("receta de pizza") dan ~0.40-0.47 y consultas vagas pero válidas ("algo para editar
    fotos") ~0.45. La similitud se devuelve y el agente decide si es relevante."""
    embedder = get_embedder()
    if embedder is None:
        return None
    try:
        vector = embedder.embed_query(query)
    except Exception as exc:
        log.warning("Búsqueda semántica no disponible, uso solo palabras: %s", exc)
        return None
    distance = ProductEmbedding.embedding.cosine_distance(vector)
    stmt, _ = filtered_query(filters)
    stmt = (
        stmt.join(ProductEmbedding, ProductEmbedding.product_id == Product.product_id)
        .add_columns(distance)
        .order_by(distance)
        .limit(CANDIDATES)
    )
    return [(p.product_id, round(1 - d, 3)) for p, d in db.execute(stmt)]


def _keyword_ranking(db: Session, query: str, filters: ProductFilters) -> list[str]:
    words = {_strip_accents(w) for w in _keywords(query)}
    if not words:
        return []
    haystack = func.lower(
        func.concat_ws(" ", Product.name, Brand.name, Product.category, Product.subcategory, Product.tags)
    )
    score = sum(case((haystack.like(f"%{w}%"), 1), else_=0) for w in words)
    stmt, _ = filtered_query(filters)
    stmt = stmt.where(score > 0).order_by(score.desc(), Product.rating.desc().nulls_last()).limit(CANDIDATES)
    return [p.product_id for p in db.scalars(stmt)]


def search_products(
    db: Session, query: str, filters: ProductFilters | None = None, limit: int = 8
) -> SearchResult:
    filters = filters or ProductFilters()
    semantic = _semantic_ranking(db, query, filters)
    keyword = _keyword_ranking(db, query, filters)

    similarity = dict(semantic or [])
    scores: dict[str, float] = {}
    matched_by: dict[str, list[str]] = {}
    for source, ranking in (("semantic", list(similarity)), ("keyword", keyword)):
        for rank, pid in enumerate(ranking):
            scores[pid] = scores.get(pid, 0) + 1 / (RRF_K + rank + 1)
            matched_by.setdefault(pid, []).append(source)

    ranked = sorted(scores, key=lambda pid: -scores[pid])[:limit]
    summaries = get_summaries(db, ranked)
    return SearchResult(
        query=query,
        mode="hybrid" if semantic is not None else "keyword",
        items=[
            SearchHit(
                product=s,
                score=round(scores[s.product_id], 5),
                similarity=similarity.get(s.product_id),
                matched_by=matched_by[s.product_id],
            )
            for s in summaries
        ],
    )
