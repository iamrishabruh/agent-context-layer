"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # Database
    database_url: str = Field(default="postgresql+asyncpg://acl:acl_dev_password@localhost:5432/acl")

    # Auth
    jwt_secret: str = Field(default="change-me-in-prod")
    jwt_alg: str = Field(default="HS256")
    jwt_expire_minutes: int = Field(default=720)

    # Model provider
    model_provider: str = Field(default="mock")  # "mock" | "anthropic"
    anthropic_api_key: str = Field(default="")
    anthropic_model: str = Field(default="claude-sonnet-4-5")

    # Embeddings
    embedding_provider: str = Field(default="deterministic")
    embedding_dim: int = Field(default=384)

    # Policy / Ingestion
    policy_file: str = Field(default="../policies/default_policy.yaml")
    stale_doc_days: int = Field(default=90)
    retrieval_top_k: int = Field(default=8)
    low_confidence_score: float = Field(default=0.30)

    # Paths
    fixtures_dir: str = Field(default="../fixtures")

    @property
    def policy_path(self) -> Path:
        return Path(self.policy_file).resolve()

    @property
    def fixtures_path(self) -> Path:
        return Path(self.fixtures_dir).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
