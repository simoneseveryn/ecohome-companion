"""Tests verifying Category 2: Persistence, Vector Retrieval, Compaction & Async Memory."""

from __future__ import annotations

from pathlib import Path

import pytest
from google.adk.events import Event
from google.adk.memory import InMemoryMemoryService
from google.adk.sessions import DatabaseSessionService, Session
from google.genai import types

from ecohome_agent.memory import (
    AsyncMemoryConsolidator,
    ConsolidatedMemoryJournal,
    HouseholdInventoryStore,
    SustainabilityKnowledgeStore,
    TokenAwareHistoryCompactor,
    build_adk_compaction_config,
)


def test_persistent_sqlite_inventory_survives_reopen(tmp_path: Path) -> None:
    """Verify household inventory persists across distinct store instances."""
    db_file = tmp_path / "persistent.db"
    store_a = HouseholdInventoryStore(db_path=db_file)

    from ecohome_agent.schemas.models import HazardLevel, ItemCondition, MaterialCategory

    store_a.upsert_item(
        household_id="home_persist",
        category=MaterialCategory.GLASS,
        item_type="glass_containers",
        quantity=8,
        unit="units",
        condition=ItemCondition.WORKING,
        room_or_location="pantry",
        hazard_level=HazardLevel.LOW,
        requires_adult_supervision=False,
        estimated_annual_co2_kg=3.84,
    )

    store_b = HouseholdInventoryStore(db_path=db_file)
    items = store_b.list_items("home_persist")
    assert len(items) == 1
    assert items[0].quantity == 8


def test_semantic_vector_knowledge_retrieval() -> None:
    """Verify TF-IDF vector retriever matches natural bilingual sustainability queries."""
    kb = SustainabilityKnowledgeStore()
    results = kb.search("my powerbank battery looks swollen and hot", top_k=2)
    assert results
    assert results[0]["spec"].item_type == "lithium_ion_battery"

    pt_results = kb.search("borra de cafe e filtro na cozinha", top_k=2)
    assert pt_results
    assert pt_results[0]["spec"].item_type == "coffee_grounds_and_tea"


def test_history_compaction_reduces_token_bloat() -> None:
    """Verify ADK EventsCompactionConfig and TokenAwareHistoryCompactor condense old turns."""
    adk_cfg = build_adk_compaction_config()
    assert adk_cfg.compaction_interval >= 1
    assert adk_cfg.token_threshold is not None

    compactor = TokenAwareHistoryCompactor(max_tokens=150, retention_messages=3, window_trigger=6)
    long_history = [
        {
            "role": "user" if i % 2 == 0 else "model",
            "content": f"Turn {i}: discussing household recycling of batteries, glass jars, LEDs and compost " * 4,
        }
        for i in range(12)
    ]
    res = compactor.compact(long_history)
    assert res.was_compacted is True
    assert res.compacted_count == 4  # 1 summary + 3 recent turns
    assert res.compacted_tokens_est < res.original_tokens_est
    assert "[Compacted summary" in res.summary_text


@pytest.mark.asyncio
async def test_database_session_service_persists_state(tmp_path: Path) -> None:
    """Verify ADK DatabaseSessionService persists sessions cleanly on SQLite async."""
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'sessions.db'}"
    service = DatabaseSessionService(db_url=db_url)

    session = await service.create_session(
        app_name="ecohome_agent",
        user_id="user_01",
        state={"age_group": "senior", "language": "pt-BR"},
    )
    fetched = await service.get_session(
        app_name="ecohome_agent",
        user_id="user_01",
        session_id=session.id,
    )
    assert fetched is not None
    assert fetched.state["age_group"] == "senior"


@pytest.mark.asyncio
async def test_async_memory_consolidator_runs_nonblocking_and_redacts_pii(
    tmp_path: Path,
) -> None:
    """Verify async background memory consolidation scrubs PII BEFORE storing to memory."""
    memory_service = InMemoryMemoryService()
    journal = ConsolidatedMemoryJournal(db_path=tmp_path / "memory.db")
    consolidator = AsyncMemoryConsolidator(
        memory_service=memory_service,
        journal=journal,
    )

    session = Session(
        id="sess_pii_01",
        app_name="ecohome_agent",
        user_id="family_01",
        events=[
            Event(
                author="user",
                content=types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=(
                                "Hi! Email me at maria.test@example.com or call +55 11 98765-4321. "
                                "My CPF is 123.456.789-00. I want to recycle 10 AA batteries."
                            )
                        )
                    ],
                ),
            )
        ],
    )

    task = consolidator.schedule_session_consolidation(session)
    assert task is not None
    await consolidator.flush()

    assert consolidator.completed_count == 1
    assert consolidator.pending_count == 0

    stored = journal.list_memories("family_01")
    assert len(stored) == 1
    summary = stored[0]["summary"]
    assert "maria.test@example.com" not in summary
    assert "123.456.789-00" not in summary
    assert "98765-4321" not in summary
    assert "[REDACTED_EMAIL]" in summary
    assert "[REDACTED_CPF]" in summary
    assert stored[0]["redactions_applied"] >= 3
