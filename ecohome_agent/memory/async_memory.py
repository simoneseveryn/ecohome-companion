"""Non-blocking asynchronous memory consolidation with active PII redaction.

Runs expensive long-term memory extraction and `memory_service.add_session_to_memory()`
calls in background `asyncio.Task` workers so user-facing conversation turns never
block on memory writes. All text is scrubbed through `PiiRedactor` BEFORE storage.
"""

from __future__ import annotations

import asyncio
import copy
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from google.adk.agents.invocation_context import InvocationContext
from google.adk.memory.base_memory_service import BaseMemoryService
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.sessions import Session

from ecohome_agent.observability.logging import get_logger
from ecohome_agent.observability.tracing import get_tracer
from ecohome_agent.security.pii_redactor import PiiRedactor, get_pii_redactor

logger = get_logger("ecohome.async_memory")
tracer = get_tracer("ecohome.async_memory")


class ConsolidatedMemoryJournal:
    """Local persistent SQLite table storing PII-scrubbed long-term household memories."""

    def __init__(self, db_path: str | Path = "./data/ecohome_inventory.db") -> None:
        self.db_path = Path(db_path)
        self._initialized = False

    def _connect(self) -> sqlite3.Connection:
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS consolidated_memories (
                    memory_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    redactions_applied INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )
        self._initialized = True

    def write_memory(
        self,
        *,
        user_id: str,
        session_id: str,
        summary: str,
        redactions_applied: int,
    ) -> str:
        self._ensure_initialized()
        memory_id = f"mem_{uuid.uuid4().hex[:8]}"
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO consolidated_memories
                    (memory_id, user_id, session_id, summary, redactions_applied, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (memory_id, user_id, session_id, summary, redactions_applied, now),
            )
        return memory_id

    def list_memories(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        self._ensure_initialized()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT memory_id, user_id, session_id, summary, redactions_applied, created_at
                FROM consolidated_memories
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]


class AsyncMemoryConsolidator:
    """Background asyncio task manager for PII-safe session memory consolidation."""

    def __init__(
        self,
        *,
        memory_service: BaseMemoryService | None = None,
        journal: ConsolidatedMemoryJournal | None = None,
        pii_redactor: PiiRedactor | None = None,
    ) -> None:
        self._memory_service = memory_service
        self._journal = journal or ConsolidatedMemoryJournal()
        self._redactor = pii_redactor or get_pii_redactor()
        self._pending_tasks: set[asyncio.Task[Any]] = set()
        self.completed_count: int = 0

    def _sanitize_session_for_memory(self, session: Session) -> tuple[Session, str, int]:
        """Deep-copy a Session and scrub all PII from event text before persistence."""
        cloned = copy.deepcopy(session)
        snippets: list[str] = []
        total_redactions = 0

        for event in getattr(cloned, "events", []) or []:
            content = getattr(event, "content", None)
            if not content or not getattr(content, "parts", None):
                continue
            author = getattr(event, "author", "unknown")
            for part in content.parts:
                text = getattr(part, "text", None)
                if text:
                    redaction = self._redactor.redact_text(text)
                    part.text = redaction.redacted_text
                    total_redactions += redaction.redacted_count
                    snippet = " ".join(redaction.redacted_text.split())
                    if snippet:
                        snippets.append(f"{author}: {snippet[:140]}")

        summary = " | ".join(snippets[-6:]) if snippets else "Session turn consolidated."
        return cloned, summary, total_redactions

    async def _consolidate_worker(
        self,
        session: Session,
        memory_service: BaseMemoryService | None = None,
    ) -> str:
        """Async worker executing PII redaction, ADK memory ingestion, and journal write."""
        with tracer.start_as_current_span("memory.async_consolidate") as span:
            span.set_attribute("ecohome.session_id", session.id)
            span.set_attribute("ecohome.user_id", session.user_id)

            sanitized_session, summary, redactions = self._sanitize_session_for_memory(session)
            span.set_attribute("ecohome.pii_redactions", redactions)

            active_memory_service = memory_service or self._memory_service
            if active_memory_service is not None:
                await active_memory_service.add_session_to_memory(sanitized_session)

            memory_id = await asyncio.to_thread(
                self._journal.write_memory,
                user_id=session.user_id,
                session_id=session.id,
                summary=summary,
                redactions_applied=redactions,
            )
            self.completed_count += 1
            logger.info(
                "async_memory_consolidated",
                memory_id=memory_id,
                session_id=session.id,
                user_id=session.user_id,
                pii_redactions_applied=redactions,
            )
            return memory_id

    def schedule_session_consolidation(
        self,
        session: Session,
        *,
        memory_service: BaseMemoryService | None = None,
    ) -> asyncio.Task[str]:
        """Fire-and-forget background consolidation without blocking UI response delivery."""
        task: asyncio.Task[str] = asyncio.create_task(
            self._consolidate_worker(session, memory_service=memory_service),
            name=f"memory-consolidate-{session.id}",
        )
        self._pending_tasks.add(task)
        task.add_done_callback(self._on_task_done)
        return task

    def _on_task_done(self, task: asyncio.Task[Any]) -> None:
        self._pending_tasks.discard(task)
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.error("async_memory_consolidation_failed", error=str(exc))

    @property
    def pending_count(self) -> int:
        """Number of background memory consolidation tasks currently in flight."""
        return len(self._pending_tasks)

    async def flush(self, timeout_seconds: float = 10.0) -> None:
        """Await all in-flight background memory tasks (for graceful shutdown and tests)."""
        if not self._pending_tasks:
            return
        await asyncio.wait_for(
            asyncio.gather(*list(self._pending_tasks), return_exceptions=True),
            timeout=timeout_seconds,
        )


class BackgroundMemoryPlugin(BasePlugin):
    """ADK Plugin scheduling non-blocking memory consolidation after every invocation turn."""

    def __init__(
        self,
        consolidator: AsyncMemoryConsolidator | None = None,
        root_agent_name: str = "eco_home_coordinator",
    ) -> None:
        super().__init__(name="background_memory_plugin")
        self.consolidator = consolidator or AsyncMemoryConsolidator()
        self.root_agent_name = root_agent_name

    async def after_run_callback(
        self,
        *,
        invocation_context: InvocationContext,
    ) -> None:
        """Trigger non-blocking background memory consolidation after any invocation finishes."""
        session = getattr(invocation_context, "session", None)
        if session is None:
            return
        runtime_memory_service = getattr(invocation_context, "memory_service", None)
        self.consolidator.schedule_session_consolidation(
            session,
            memory_service=runtime_memory_service,
        )
