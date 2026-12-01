"""Application settings powered by Pydantic Settings with Secret Manager integration.

No API keys or database credentials are ever hardcoded. Local development reads
environment variables from `.env`; cloud deployments fetch sensitive secrets
through `SecretProvider` backed by Google Cloud Secret Manager.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class EcoHomeSettings(BaseSettings):
    """Typed runtime configuration for EcoHome Companion."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application identity
    app_name: str = Field(default="ecohome_companion")
    environment: Literal["local", "staging", "production"] = Field(default="local")

    # Google Cloud / Vertex AI configuration
    google_genai_use_vertexai: bool = Field(default=False, alias="GOOGLE_GENAI_USE_VERTEXAI")
    google_cloud_project: str | None = Field(default=None, alias="GOOGLE_CLOUD_PROJECT")
    google_cloud_location: str = Field(default="us-central1", alias="GOOGLE_CLOUD_LOCATION")
    agent_engine_id: str | None = Field(default=None, alias="AGENT_ENGINE_ID")

    # Secret Manager configuration (zero hardcoded secret values)
    use_secret_manager: bool = Field(default=False, alias="USE_SECRET_MANAGER")
    gemini_api_key_secret_name: str = Field(
        default="ecohome-gemini-api-key",
        alias="GEMINI_API_KEY_SECRET_NAME",
    )
    db_url_secret_name: str = Field(
        default="ecohome-session-db-url",
        alias="DB_URL_SECRET_NAME",
    )

    # Strategic Model Routing tiers
    fast_model: str = Field(default="gemini-2.5-flash", alias="ECOHOME_FAST_MODEL")
    reasoning_model: str = Field(default="gemini-2.5-pro", alias="ECOHOME_REASONING_MODEL")

    # Persistent session & household inventory storage
    session_db_url: str = Field(
        default="sqlite+aiosqlite:///./data/ecohome_sessions.db",
        alias="SESSION_DB_URL",
    )
    inventory_db_path: str = Field(
        default="./data/ecohome_inventory.db",
        alias="INVENTORY_DB_PATH",
    )
    vertex_search_datastore_id: str | None = Field(
        default=None,
        alias="VERTEX_SEARCH_DATASTORE_ID",
    )

    # Context compaction & caching
    compaction_interval_turns: int = Field(default=4, ge=1, alias="COMPACTION_INTERVAL_TURNS")
    compaction_overlap_size: int = Field(default=1, ge=0, alias="COMPACTION_OVERLAP_SIZE")
    compaction_token_threshold: int = Field(
        default=8000,
        ge=500,
        alias="COMPACTION_TOKEN_THRESHOLD",
    )
    compaction_retention_events: int = Field(
        default=6,
        ge=1,
        alias="COMPACTION_RETENTION_EVENTS",
    )
    enable_context_caching: bool = Field(default=False, alias="ENABLE_CONTEXT_CACHING")

    # Security, PII redaction, and guardrails
    enable_cloud_dlp: bool = Field(default=False, alias="ENABLE_CLOUD_DLP")
    enable_model_armor: bool = Field(default=False, alias="ENABLE_MODEL_ARMOR")
    model_armor_template_id: str | None = Field(default=None, alias="MODEL_ARMOR_TEMPLATE_ID")

    # Observability & Distributed Tracing
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_json: bool = Field(default=True, alias="LOG_JSON")
    otel_service_name: str = Field(default="ecohome-companion", alias="OTEL_SERVICE_NAME")
    otel_exporter_mode: Literal["none", "console", "cloud_trace", "otlp"] = Field(
        default="none",
        alias="OTEL_EXPORTER_MODE",
    )
    otel_exporter_otlp_endpoint: str = Field(
        default="http://localhost:4318/v1/traces",
        alias="OTEL_EXPORTER_OTLP_ENDPOINT",
    )


@lru_cache(maxsize=1)
def get_settings() -> EcoHomeSettings:
    """Return a cached EcoHomeSettings instance."""
    return EcoHomeSettings()
