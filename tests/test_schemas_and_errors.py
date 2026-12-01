"""Tests verifying Category 1: Explicit JSON Schemas, Docstrings, Naming, and Guided Errors."""

from __future__ import annotations

import inspect

import pytest
from pydantic import ValidationError

from ecohome_agent.schemas.models import (
    MaterialCategory,
    RegisterHouseholdItemInput,
    SwapSimulationInput,
    export_all_tool_json_schemas,
)
from ecohome_agent.tools import (
    calculate_household_carbon_footprint,
    generate_age_adapted_eco_action_checklist,
    list_household_inventory_items,
    lookup_safe_disposal_and_reuse_protocol,
    register_household_item_to_inventory,
    remove_household_item_from_inventory,
    schedule_hazardous_waste_dropoff_plan,
    set_household_accessibility_profile,
    simulate_sustainable_swap_co2_savings,
)

ALL_TOOLS = [
    register_household_item_to_inventory,
    list_household_inventory_items,
    remove_household_item_from_inventory,
    calculate_household_carbon_footprint,
    simulate_sustainable_swap_co2_savings,
    lookup_safe_disposal_and_reuse_protocol,
    schedule_hazardous_waste_dropoff_plan,
    set_household_accessibility_profile,
    generate_age_adapted_eco_action_checklist,
]


def test_all_tools_have_comprehensive_docstrings_and_descriptive_names() -> None:
    """Verify every tool has explicit Google-style docstrings (Args/Returns) and specific names."""
    for fn in ALL_TOOLS:
        assert len(fn.__name__.split("_")) >= 4, f"Tool name too generic: {fn.__name__}"
        doc = inspect.getdoc(fn) or ""
        assert "Args:" in doc, f"Missing Args section in {fn.__name__}"
        assert "Returns:" in doc, f"Missing Returns section in {fn.__name__}"
        assert len(doc) >= 200, f"Docstring too brief in {fn.__name__}"


def test_explicit_json_schemas_enforce_strict_validation() -> None:
    """Verify Pydantic JSON schemas and ADK FunctionTool declarations expose strict constraints."""
    from google.adk.tools import FunctionTool

    schemas = export_all_tool_json_schemas()
    assert "RegisterHouseholdItemInput" in schemas
    assert "RegisterHouseholdItemResponse" in schemas
    assert "RemoveHouseholdItemResponse" in schemas
    assert "CarbonFootprintReport" in schemas
    assert "ToolErrorResponse" in schemas
    assert schemas["RegisterHouseholdItemInput"]["additionalProperties"] is False

    # Verify ADK tool declarations export Literal enum constraints directly to the LLM
    reg_decl = FunctionTool(register_household_item_to_inventory)._get_declaration()
    assert reg_decl is not None and reg_decl.parameters_json_schema is not None
    reg_props = reg_decl.parameters_json_schema["properties"]
    assert set(reg_props["category"]["enum"]) == {c.value for c in MaterialCategory}
    assert "working" in reg_props["condition"]["enum"]

    prof_decl = FunctionTool(set_household_accessibility_profile)._get_declaration()
    assert prof_decl is not None and prof_decl.parameters_json_schema is not None
    prof_props = prof_decl.parameters_json_schema["properties"]
    assert set(prof_props["age_group"]["enum"]) == {"child", "adult", "senior"}
    assert set(prof_props["language"]["enum"]) == {"pt-BR", "en"}

    with pytest.raises(ValidationError):
        RegisterHouseholdItemInput(
            category=MaterialCategory.LIGHT_BULBS,
            item_type="incandescent_bulb",
            quantity=-5,
        )

    with pytest.raises(ValidationError):
        SwapSimulationInput(
            current_item_type="incandescent_bulb",
            quantity=4,
            horizon_years=25,
        )


def test_guided_error_handling_never_crashes_and_provides_recovery(
    isolated_inventory_store,
) -> None:
    """Verify invalid tool inputs return structured recovery guidance instead of exceptions."""
    bad_cat = register_household_item_to_inventory(
        category="invalid_bucket",
        item_type="incandescent_bulb",
        quantity=3,
    )
    assert bad_cat["status"] == "error"
    assert bad_cat["error_code"] == "INVALID_MATERIAL_CATEGORY"
    assert bad_cat["retryable"] is True
    assert "light_bulbs" in bad_cat["valid_options"]
    assert "recovery_instructions" in bad_cat

    bad_item = register_household_item_to_inventory(
        category="batteries",
        item_type="nuclear_reactor_cell",
        quantity=1,
    )
    assert bad_item["status"] == "error"
    assert bad_item["error_code"] == "UNKNOWN_ITEM_TYPE"
    assert len(bad_item["valid_options"]) >= 1

    mismatch = register_household_item_to_inventory(
        category="glass",
        item_type="incandescent_bulb",
        quantity=2,
    )
    assert mismatch["status"] == "error"
    assert mismatch["error_code"] == "CATEGORY_MISMATCH"
    assert mismatch["valid_options"] == ["light_bulbs"]

    empty_audit = calculate_household_carbon_footprint(household_id="empty_home")
    assert empty_audit["status"] == "error"
    assert empty_audit["error_code"] == "EMPTY_HOUSEHOLD_INVENTORY"
    assert "register_household_item_to_inventory" in empty_audit["recovery_instructions"]
