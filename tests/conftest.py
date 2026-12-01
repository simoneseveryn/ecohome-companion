"""Shared pytest fixtures providing isolated SQLite storage per test."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from ecohome_agent.memory.inventory_store import (
    HouseholdInventoryStore,
    set_inventory_store_for_tests,
)


@pytest.fixture
def isolated_inventory_store(tmp_path: Path) -> Iterator[HouseholdInventoryStore]:
    """Provide an isolated temporary SQLite inventory database for each test."""
    store = HouseholdInventoryStore(db_path=tmp_path / "test_inventory.db")
    set_inventory_store_for_tests(store)
    try:
        yield store
    finally:
        set_inventory_store_for_tests(None)
