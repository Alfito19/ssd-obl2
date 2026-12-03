"""Embeddings de productos (indexación) y de consultas (búsqueda).

Chunking: UN documento por producto. Las fichas son cortas (~150 palabras), así que
partirlas solo perdería contexto; y como cada producto es una unidad que se recomienda
entera, el "chunk" natural es el producto.

`not_recommended_for` NO se incluye en el texto a embeber: "no recomendado para gaming"
quedaría cerca de consultas sobre gaming. Ese dato lo usa el LLM al razonar.
"""

import hashlib
import logging
import time
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.models import EMBEDDING_DIMENSIONS, Product, ProductEmbedding

log = logging.getLogger(__name__)

BATCH_SIZE = 100


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class GeminiEmbedder:
    def __init__(self, api_key: str, model: str, dimensions: int):
        from google import genai

        self.client = genai.Client(api_key=api_key)
        self.model_name = model
        self.dimensions = dimensions

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        from google.genai import types

        config = types.EmbedContentConfig(task_type=task_type, output_dimensionality=self.dimensions)
        # Cada texto como un Content separado: con una lista de strings, gemini-embedding-2
        # (multimodal) los combina en UN solo embedding.
        contents = [types.Content(parts=[types.Part(text=t)]) for t in texts]
        for attempt in range(4):
            try:
                result = self.client.models.embed_content(
                    model=self.model_name, contents=contents, config=config
                )
                if len(result.embeddings) != len(texts):
                    raise RuntimeError(
                        f"Se pidieron {len(texts)} embeddings y llegaron {len(result.embeddings)}"
                    )
                return [e.values for e in result.embeddings]
            except Exception as exc:  # 429 / 5xx: reintento con espera exponencial
                if attempt == 3:
                    raise
                wait = 2**attempt
                log.warning("Embedding falló (%s), reintento en %ss", exc, wait)
                time.sleep(wait)
        return []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), BATCH_SIZE):
            vectors.extend(self._embed(texts[i : i + BATCH_SIZE], "RETRIEVAL_DOCUMENT"))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]


_override: Embedder | None = None
_default: Embedder | None = None


def set_embedder(embedder: Embedder | None) -> None:
    """Permite inyectar un embedder falso en los tests."""
    global _override
    _override = embedder


def get_embedder() -> Embedder | None:
    """Devuelve None si no hay API key: la búsqueda cae a modo por palabras."""
    global _default
    if _override is not None:
        return _override
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    if _default is None:
        _default = GeminiEmbedder(
            settings.gemini_api_key, settings.embedding_model, EMBEDDING_DIMENSIONS
        )
    return _default


def product_document(p: Product) -> str:
    specs = "; ".join(
        f"{s.attribute_name}: {s.value_text or f'{s.value_number:g} {s.unit or ''}'.strip()}"
        for s in p.specifications
    )
    parts = [
        f"{p.name}. Brand: {p.brand.name}. Category: {p.category} > {p.subcategory}.",
        p.short_description,
        p.description,
        f"Recommended for: {p.recommended_for}." if p.recommended_for else "",
        f"Key features: {p.key_features}." if p.key_features else "",
        f"Tags: {p.tags}." if p.tags else "",
        f"Specifications: {specs}." if specs else "",
    ]
    return " ".join(x for x in parts if x)


def build_product_index(db: Session, embedder: Embedder) -> int:
    """Embebe los productos nuevos o modificados. Devuelve cuántos embebió.
    Idempotente: compara un hash del documento para no re-embeber lo que no cambió."""
    products = db.scalars(
        select(Product).options(selectinload(Product.brand), selectinload(Product.specifications))
    ).all()
    existing = {e.product_id: e for e in db.scalars(select(ProductEmbedding))}

    pending: list[tuple[Product, str, str]] = []
    for p in products:
        doc = product_document(p)
        digest = hashlib.sha256(f"{embedder.model_name}|{doc}".encode()).hexdigest()
        current = existing.get(p.product_id)
        if current is None or current.content_hash != digest:
            pending.append((p, doc, digest))

    if not pending:
        return 0
    vectors = embedder.embed_documents([doc for _, doc, _ in pending])
    for (p, _, digest), vector in zip(pending, vectors, strict=True):
        db.merge(
            ProductEmbedding(
                product_id=p.product_id,
                content_hash=digest,
                model=embedder.model_name,
                embedding=vector,
            )
        )
    db.commit()
    log.info("Índice semántico: %d productos embebidos", len(pending))
    return len(pending)
