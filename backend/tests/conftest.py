"""Los tests corren contra una base Postgres separada (<db>_test), nunca la real.
Se crea vacía en cada corrida de pytest y se le importa el dataset."""

import os

from sqlalchemy.engine import make_url

# Debe ejecutarse ANTES de importar app.* (el engine se crea al importar)
_url = make_url(
    os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://mercanova:mercanova@localhost:5432/mercanova"
    )
)
TEST_DB_NAME = f"{_url.database}_test"
os.environ["DATABASE_URL"] = _url.set(database=TEST_DB_NAME).render_as_string(
    hide_password=False
)
# Los tests nunca llaman a servicios externos: se usan dobles (fake embedder, fake LLM)
os.environ["GEMINI_API_KEY"] = ""

import pytest  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.core.config import get_settings  # noqa: E402


def _create_test_database() -> None:
    admin = create_engine(
        _url.set(database="postgres").render_as_string(hide_password=False),
        isolation_level="AUTOCOMMIT",
    )
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    admin.dispose()


class FakeEmbedder:
    """Embedding determinístico tipo 'bolsa de palabras' con hashing: textos que comparten
    palabras quedan cerca. Suficiente para testear el pipeline sin llamar a Gemini."""

    model_name = "fake-embedder"

    def __init__(self):
        self.calls = 0

    def _vector(self, text: str) -> list[float]:
        import hashlib
        import math
        import re

        from app.db.models import EMBEDDING_DIMENSIONS

        vec = [0.0] * EMBEDDING_DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % EMBEDDING_DIMENSIONS] += 1
        norm = math.sqrt(sum(v * v for v in vec)) or 1
        return [v / norm for v in vec]

    def embed_documents(self, texts):
        self.calls += 1
        return [self._vector(t) for t in texts]

    def embed_query(self, text):
        self.calls += 1
        return self._vector(text)


@pytest.fixture(scope="session")
def fake_embedder():
    return FakeEmbedder()


@pytest.fixture(scope="session", autouse=True)
def seeded_database(fake_embedder):
    get_settings.cache_clear()
    _create_test_database()
    from app.db.init_db import init_db
    from app.services.embeddings import set_embedder

    set_embedder(fake_embedder)
    init_db()
    yield


@pytest.fixture
def db():
    from app.db.session import SessionLocal

    with SessionLocal() as session:
        yield session
