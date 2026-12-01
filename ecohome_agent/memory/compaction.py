"""Context bloat management: ADK EventsCompactionConfig, Context Caching, and token compaction.

Prevents long multi-turn household sustainability conversations from overflowing
the model context window or ballooning token costs:
1. Configures ADK's native `EventsCompactionConfig` (turn-based sliding window +
   token-threshold summarization) on the `App`.
2. Configures ADK's `ContextCacheConfig` for Gemini Context Caching of static
   system instructions and sustainability protocols when enabled.
3. Provides `TokenAwareHistoryCompactor` for deterministic offline compaction and
   CLI history management.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps.app import EventsCompactionConfig

from ecohome_agent.config.settings import EcoHomeSettings, get_settings


def build_adk_compaction_config(
    settings: EcoHomeSettings | None = None,
) -> EventsCompactionConfig:
    """Build ADK's native EventsCompactionConfig combining sliding-window & token limits."""
    cfg = settings or get_settings()
    return EventsCompactionConfig(
        compaction_interval=cfg.compaction_interval_turns,
        overlap_size=cfg.compaction_overlap_size,
        token_threshold=cfg.compaction_token_threshold,
        event_retention_size=cfg.compaction_retention_events,
    )


def build_adk_context_cache_config(
    settings: EcoHomeSettings | None = None,
) -> ContextCacheConfig | None:
    """Build Gemini ContextCacheConfig when context caching is enabled in settings."""
    cfg = settings or get_settings()
    if not cfg.enable_context_caching:
        return None
    return ContextCacheConfig(
        cache_intervals=10,
        ttl_seconds=1800,
        min_tokens=2048,
    )


@dataclass(frozen=True)
class CompactionResult:
    """Audit summary of a history compaction pass."""

    compacted_messages: list[dict[str, str]]
    original_count: int
    compacted_count: int
    original_tokens_est: int
    compacted_tokens_est: int
    was_compacted: bool
    summary_text: str


class TokenAwareHistoryCompactor:
    """Deterministic sliding-window + token-budget history compactor.

    Retains the most recent `retention_messages` turns verbatim and condenses older
    messages into a concise structured summary message whenever total estimated
    tokens exceed `max_tokens` or message count exceeds `window_trigger`.
    """

    def __init__(
        self,
        *,
        max_tokens: int = 2000,
        retention_messages: int = 4,
        window_trigger: int = 8,
    ) -> None:
        self.max_tokens = max_tokens
        self.retention_messages = max(retention_messages, 1)
        self.window_trigger = max(window_trigger, self.retention_messages + 1)

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Fast heuristic token estimator (~4 characters per token)."""
        return max(1, (len(text) + 3) // 4)

    def estimate_history_tokens(self, messages: list[dict[str, str]]) -> int:
        """Estimate total tokens across a sequence of role/content message dicts."""
        return sum(self.estimate_tokens(m.get("content", "")) for m in messages)

    def compact(self, messages: list[dict[str, str]]) -> CompactionResult:
        """Compact older conversation turns if token budget or turn count is exceeded."""
        original_tokens = self.estimate_history_tokens(messages)
        if len(messages) <= self.retention_messages or (
            original_tokens <= self.max_tokens and len(messages) < self.window_trigger
        ):
            return CompactionResult(
                compacted_messages=list(messages),
                original_count=len(messages),
                compacted_count=len(messages),
                original_tokens_est=original_tokens,
                compacted_tokens_est=original_tokens,
                was_compacted=False,
                summary_text="",
            )

        older = messages[: -self.retention_messages]
        recent = messages[-self.retention_messages :]

        # Extract concise highlights from older turns
        highlights: list[str] = []
        for msg in older:
            role = msg.get("role", "user")
            snippet = " ".join(msg.get("content", "").split())
            if len(snippet) > 120:
                snippet = snippet[:117] + "..."
            if snippet:
                highlights.append(f"- {role}: {snippet}")

        summary_text = (
            f"[Compacted summary of {len(older)} earlier turns]\n"
            + "\n".join(highlights[-6:])
        )
        summary_msg: dict[str, str] = {"role": "system", "content": summary_text}
        compacted = [summary_msg, *recent]
        compacted_tokens = self.estimate_history_tokens(compacted)

        return CompactionResult(
            compacted_messages=compacted,
            original_count=len(messages),
            compacted_count=len(compacted),
            original_tokens_est=original_tokens,
            compacted_tokens_est=compacted_tokens,
            was_compacted=True,
            summary_text=summary_text,
        )


def describe_compaction_strategy(settings: EcoHomeSettings | None = None) -> dict[str, Any]:
    """Return a JSON-serializable overview of active context management settings."""
    cfg = settings or get_settings()
    return {
        "adk_compaction_interval_turns": cfg.compaction_interval_turns,
        "adk_compaction_overlap_size": cfg.compaction_overlap_size,
        "adk_compaction_token_threshold": cfg.compaction_token_threshold,
        "adk_compaction_retention_events": cfg.compaction_retention_events,
        "context_caching_enabled": cfg.enable_context_caching,
    }
