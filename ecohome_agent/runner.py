"""Production and local ADK Runner factory with persistent sessions, memory bank, and telemetry.

Connects:
- Persistent Session State: `DatabaseSessionService` (SQLite async locally, Cloud SQL
  PostgreSQL in GCP) — URL retrieved securely via `SecretProvider`.
- Long-Term Memory: `VertexAiMemoryBankService` (when `AGENT_ENGINE_ID` is configured) or
  `InMemoryMemoryService` paired with `AsyncMemoryConsolidator` for non-blocking background
  PII-scrubbed memory consolidation.
- Observability: Configures OpenTelemetry tracing and structured JSON logging on startup.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from google.adk.memory import InMemoryMemoryService, VertexAiMemoryBankService
from google.adk.memory.base_memory_service import BaseMemoryService
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService, InMemorySessionService
from google.adk.sessions.base_session_service import BaseSessionService

from ecohome_agent.agent import build_adk_app
from ecohome_agent.config.settings import EcoHomeSettings, get_settings
from ecohome_agent.memory.async_memory import (
    AsyncMemoryConsolidator,
    ConsolidatedMemoryJournal,
)
from ecohome_agent.observability.logging import configure_structured_logging, get_logger
from ecohome_agent.observability.tracing import configure_tracing
from ecohome_agent.security.secrets import SecretProvider

logger = get_logger("ecohome.runner")


@dataclass
class EcoHomeRuntime:
    """Bundled runtime handles for running EcoHome Companion cleanly and shutting down."""

    runner: Runner
    session_service: BaseSessionService
    memory_service: BaseMemoryService
    memory_consolidator: AsyncMemoryConsolidator
    settings: EcoHomeSettings

    async def shutdown(self) -> None:
        """Flush in-flight async background memory tasks cleanly before exit."""
        await self.memory_consolidator.flush()


def _bootstrap_secrets(settings: EcoHomeSettings) -> str:
    """Resolve runtime secrets via Secret Manager / env vars and return session DB URL."""
    load_dotenv(override=False)
    provider = SecretProvider(
        project_id=settings.google_cloud_project,
        use_secret_manager=settings.use_secret_manager,
    )

    if not settings.google_genai_use_vertexai:
        api_key = provider.get_secret(
            secret_name=settings.gemini_api_key_secret_name,
            env_var="GOOGLE_API_KEY",
            required=False,
        )
        if api_key:
            os.environ["GOOGLE_API_KEY"] = api_key

    db_url = provider.get_secret(
        secret_name=settings.db_url_secret_name,
        env_var="SESSION_DB_URL",
        required=False,
        default=settings.session_db_url,
    )
    return db_url or settings.session_db_url


def create_session_service(db_url: str, *, in_memory: bool = False) -> BaseSessionService:
    """Create a persistent DatabaseSessionService (or InMemorySessionService for fast tests)."""
    if in_memory:
        return InMemorySessionService()

    # Ensure parent folder exists for local SQLite file URLs
    if db_url.startswith("sqlite+aiosqlite:///") and ":memory:" not in db_url:
        raw_path = db_url.replace("sqlite+aiosqlite:///", "", 1)
        Path(raw_path).parent.mkdir(parents=True, exist_ok=True)

    return DatabaseSessionService(db_url=db_url)


def create_memory_service(settings: EcoHomeSettings) -> BaseMemoryService:
    """Create VertexAiMemoryBankService when configured in GCP, else InMemoryMemoryService."""
    if settings.google_cloud_project and settings.agent_engine_id:
        return VertexAiMemoryBankService(
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
            agent_engine_id=settings.agent_engine_id,
        )
    return InMemoryMemoryService()


def create_runtime(
    *,
    settings: EcoHomeSettings | None = None,
    in_memory_sessions: bool = False,
) -> EcoHomeRuntime:
    """Initialize observability, secrets, persistent sessions, async memory, and ADK Runner."""
    cfg = settings or get_settings()

    configure_tracing(
        service_name=cfg.otel_service_name,
        exporter_mode=cfg.otel_exporter_mode,
        project_id=cfg.google_cloud_project,
        otlp_endpoint=cfg.otel_exporter_otlp_endpoint,
    )
    configure_structured_logging(
        level=cfg.log_level,
        json_output=cfg.log_json,
    )

    session_db_url = _bootstrap_secrets(cfg)
    session_service = create_session_service(session_db_url, in_memory=in_memory_sessions)
    memory_service = create_memory_service(cfg)
    journal = ConsolidatedMemoryJournal(db_path=cfg.inventory_db_path)
    consolidator = AsyncMemoryConsolidator(
        memory_service=memory_service,
        journal=journal,
    )

    adk_app = build_adk_app(settings=cfg, memory_consolidator=consolidator)
    runner = Runner(
        app=adk_app,
        session_service=session_service,
        memory_service=memory_service,
        auto_create_session=True,
    )

    logger.info(
        "ecohome_runtime_initialized",
        environment=cfg.environment,
        fast_model=cfg.fast_model,
        reasoning_model=cfg.reasoning_model,
        session_backend=type(session_service).__name__,
        memory_backend=type(memory_service).__name__,
    )
    return EcoHomeRuntime(
        runner=runner,
        session_service=session_service,
        memory_service=memory_service,
        memory_consolidator=consolidator,
        settings=cfg,
    )
