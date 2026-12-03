"""Configuración central. Todo valor sensible o dependiente del entorno
se lee de variables de entorno (ver .env.example en la raíz)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"

    # Base de datos
    database_url: str = "postgresql+psycopg://mercanova:mercanova@localhost:5432/mercanova"

    # LLM (Google Gemini)
    gemini_api_key: str = ""
    llm_model: str = "gemini-3.5-flash-lite"
    # minimal | low | medium | high (no todos los modelos soportan todos los niveles)
    llm_thinking_level: str = "minimal"
    embedding_model: str = "gemini-embedding-2"

    # Dataset inicial (se importa automáticamente si la base está vacía)
    dataset_path: str = "data/MercaNova_dataset_obligatorio_2.xlsx"

    # Voz (faster-whisper local)
    whisper_model: str = "base"
    whisper_language: str = "es"  # vacío = detección automática


@lru_cache
def get_settings() -> Settings:
    return Settings()
