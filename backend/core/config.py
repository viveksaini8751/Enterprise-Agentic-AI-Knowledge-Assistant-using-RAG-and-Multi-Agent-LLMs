
"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized runtime settings with safe defaults."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Enterprise AI Knowledge Hub"
    app_version: str = "2.0.0"
    environment: str = "development"
    debug: bool = False

    # Paths
    data_dir: Path = PROJECT_ROOT / "data"
    uploads_dir: Path = PROJECT_ROOT / "data" / "uploads"
    default_csv_path: Path = (
        PROJECT_ROOT / "data" / "company-document-text.csv"
    )
    chroma_persist_dir: Path = PROJECT_ROOT / "chroma_db"
    chroma_collection_name: str = "company_documents"
    sqlite_fallback_path: Path = (
        PROJECT_ROOT / "data" / "enterprise_ai.db"
    )

    # Database
    database_url: str = ""

    # Embedding and Chunking
    embedding_model_name: str = "all-MiniLM-L6-v2"
    embedding_batch_size: int = 64
    chunk_size: int = 120
    chunk_overlap: int = 20

    # Retrieval
    top_k: int = 5
    candidate_k: int = 12
    hybrid_alpha: float = 0.6
    min_relevance_score: float = 0.15

    # Local Ollama
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = 120.0

    # Groq Cloud
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # LLM Provider
    llm_provider: str = "groq"

    # Common LLM settings
    llm_temperature: float = 0.0
    llm_max_tokens: int = 384

    # Security and Uploads
    max_upload_size_mb: int = 25

    allowed_extensions: List[str] = Field(
        default_factory=lambda: [
            ".pdf",
            ".docx",
            ".txt",
            ".csv",
            ".xlsx",
        ]
    )

    # CORS
    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    rate_limit_requests_per_minute: int = 60

    @property
    def effective_database_url(self) -> str:
        """Return configured database URL or local SQLite fallback."""

        if self.database_url.strip():
            return self.database_url.strip()

        sqlite_path = self.sqlite_fallback_path.resolve().as_posix()
        return f"sqlite:///{sqlite_path}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings singleton."""

    settings = Settings()

    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)

    return settings
