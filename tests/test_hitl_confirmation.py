"""Tests verifying Category 3.4: Human-in-the-Loop (HITL) confirmation hooks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ecohome_agent.tools import (
    list_household_inventory_items,
    register_household_item_to_inventory,
    remove_household_item_from_inventory,
    schedule_hazardous_waste_dropoff_plan,
)


@dataclass
class _FakeConfirmation:
    confirmed: bool


class _FakeToolContext:
    """Minimal ToolContext double to test ADK request_confirmation pause & resume flow."""

    def __init__(
        self,
        *,
        state: dict[str, Any] | None = None,
        tool_confirmation: _FakeConfirmation | None = None,
    ) -> None:
        self.state: dict[str, Any] = state or {}
        self.tool_confirmation = tool_confirmation
        self.confirmation_requests: list[dict[str, Any]] = []

    def request_confirmation(self, *, hint: str = "", payload: Any = None) -> None:
        self.confirmation_requests.append({"hint": hint, "payload": payload})


def test_inventory_deletion_requires_hitl_confirmation(isolated_inventory_store) -> None:
    """Deleting a household item pauses for approval, respects rejection, and deletes on confirm."""
    home = "hitl_home"
    created = register_household_item_to_inventory(
        category="electronics",
        item_type="smartphone",
        quantity=1,
        household_id=home,
    )
    item_id = created["item"]["item_id"]

    # 1. First invocation pauses and triggers request_confirmation
    ctx_pause = _FakeToolContext(state={"household_id": home})
    paused = remove_household_item_from_inventory(
        item_id=item_id,
        reason="donated",
        tool_context=ctx_pause,  # type: ignore[arg-type]
    )
    assert paused["status"] == "pending_confirmation"
    assert len(ctx_pause.confirmation_requests) == 1
    assert list_household_inventory_items(household_id=home)["total_entries"] == 1

    # 2. Rejected confirmation keeps record intact
    ctx_reject = _FakeToolContext(
        state={"household_id": home},
        tool_confirmation=_FakeConfirmation(confirmed=False),
    )
    rejected = remove_household_item_from_inventory(
        item_id=item_id,
        reason="donated",
        tool_context=ctx_reject,  # type: ignore[arg-type]
    )
    assert rejected["status"] == "cancelled"
    assert list_household_inventory_items(household_id=home)["total_entries"] == 1

    # 3. Approved confirmation executes deletion
    ctx_approve = _FakeToolContext(
        state={"household_id": home},
        tool_confirmation=_FakeConfirmation(confirmed=True),
    )
    deleted = remove_household_item_from_inventory(
        item_id=item_id,
        reason="donated",
        tool_context=ctx_approve,  # type: ignore[arg-type]
    )
    assert deleted["status"] == "deleted"
    assert list_household_inventory_items(household_id=home)["total_entries"] == 0


def test_hazardous_dropoff_requires_adult_and_hitl_confirmation(
    isolated_inventory_store,
) -> None:
    """Hazardous drop-off rejects adult_responsible=False and pauses for human confirmation."""
    # Without adult responsibility -> guided error
    blocked = schedule_hazardous_waste_dropoff_plan(
        item_types=["lithium_ion_battery", "cfl_fluorescent_bulb"],
        planned_date="2026-12-20",
        adult_responsible=False,
    )
    assert blocked["status"] == "error"
    assert blocked["error_code"] == "ADULT_SUPERVISION_REQUIRED"

    # With adult_responsible=True -> pauses via request_confirmation first
    ctx_pause = _FakeToolContext(state={"household_id": "safe_home"})
    paused = schedule_hazardous_waste_dropoff_plan(
        item_types=["lithium_ion_battery", "cfl_fluorescent_bulb"],
        planned_date="2026-12-20",
        adult_responsible=True,
        tool_context=ctx_pause,  # type: ignore[arg-type]
    )
    assert paused["status"] == "pending_confirmation"
    assert len(ctx_pause.confirmation_requests) == 1
    assert len(paused["safety_warnings"]) >= 2

    # Confirmed -> persists plan and returns plan_id
    ctx_confirm = _FakeToolContext(
        state={"household_id": "safe_home"},
        tool_confirmation=_FakeConfirmation(confirmed=True),
    )
    scheduled = schedule_hazardous_waste_dropoff_plan(
        item_types=["lithium_ion_battery", "cfl_fluorescent_bulb"],
        planned_date="2026-12-20",
        adult_responsible=True,
        tool_context=ctx_confirm,  # type: ignore[arg-type]
    )
    assert scheduled["status"] == "scheduled"
    assert scheduled["plan_id"].startswith("plan_")
