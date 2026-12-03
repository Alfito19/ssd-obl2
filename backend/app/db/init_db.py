"""Se ejecuta al arrancar el contenedor: crea el esquema e importa el dataset.

Uso: python -m app.db.init_db
"""

import logging

from sqlalchemy import text

from app.core.config import get_settings
from app.db.models import Base
from app.db.seed import seed_database
from app.db.session import SessionLocal, engine
from app.services.embeddings import build_product_index, get_embedder

log = logging.getLogger(__name__)


def init_db() -> None:
    with engine.begin() as conn:
        # pgvector: se usa en la Fase 3 (búsqueda semántica)
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db, get_settings().dataset_path)
        build_search_index(db)


def build_search_index(db) -> None:
    """No es fatal: si falla (sin key, sin red, cuota), la app arranca igual y la
    búsqueda funciona por palabras hasta el próximo arranque."""
    embedder = get_embedder()
    if embedder is None:
        log.warning("GEMINI_API_KEY no configurada: búsqueda semántica deshabilitada")
        return
    try:
        build_product_index(db, embedder)
    except Exception as exc:
        db.rollback()
        log.warning("No se pudo construir el índice semántico: %s", exc)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    init_db()
