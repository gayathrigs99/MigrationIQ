"""Application settings, loaded from environment variables or a .env file."""

from functools import lru_cache
from pathlib import Path
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    gemini_api_key: str = Field(default="", repr=False)
    llm_model: str = Field(
        default="", validation_alias=AliasChoices("LLM_MODEL", "GEMINI_MODEL")
    )

    chroma_persist_directory: Path = PROJECT_ROOT / "main" / "chroma_db"
    knowledge_base_directory: Path = PROJECT_ROOT / "knowledge_base"
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    log_level: str = "INFO"

    retrieval_results_per_construct: int = 2
    retrieval_max_references: int = 8
    max_correction_attempts: int = 2


@lru_cache
def get_settings() -> Settings:
    return Settings()
