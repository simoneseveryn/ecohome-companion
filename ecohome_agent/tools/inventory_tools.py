"""Household inventory CRUD tools with strict Pydantic validation, guided errors, and HITL deletion."""

from __future__ import annotations

from typing import Any, Literal

from google.adk.tools.tool_context import ToolContext
from pydantic import ValidationError

from ecohome_agent.data.sustainability_catalog import (
    find_catalog_item,
    list_valid_item_types,
    resolve_item_alias,
)
from ecohome_agent.memory.inventory_store import get_inventory_store, get_knowledge_store
from ecohome_agent.schemas.models import (
    HazardLevel,
    InventoryListResponse,
    ItemCondition,
    MaterialCategory,
    RegisterHouseholdItemInput,
    RegisterHouseholdItemResponse,
    RemoveHouseholdItemResponse,
    ToolErrorResponse,
)


def register_household_item_to_inventory(
    category: Literal["electronics", "batteries", "glass", "light_bulbs", "organic_waste"],
    item_type: str,
    quantity: float,
    condition: Literal[
        "working", "consumable_active", "damaged", "broken", "end_of_life"
    ] = "working",
    room_or_location: str = "general",
    unit: str = "",
    notes: str = "",
    household_id: str = "default_home",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Register or update a household item in the persistent sustainability inventory.

    Use this tool whenever the user mentions electronic devices, batteries/cells,
    glass containers or broken glass, light bulbs, or organic kitchen waste they
    use or keep at home. Calculates estimated annual CO2e footprint and assesses
    handling hazard level automatically.

    Args:
        category: Material pillar category. Must be one of: 'electronics',
            'batteries', 'glass', 'light_bulbs', or 'organic_waste'.
        item_type: Specific item subtype or bilingual alias (e.g., 'smartphone',
            'laptop_computer', 'alkaline_aa_aaa', 'lithium_ion_battery',
            'button_coin_battery', 'glass_containers', 'broken_glass_and_mirrors',
            'incandescent_bulb', 'cfl_fluorescent_bulb', 'led_bulb',
            'food_scraps_weekly_kg', 'coffee_grounds_and_tea', 'used_cooking_oil').
        quantity: Positive numeric count (number of units, kg/week for food scraps,
            or liters/month for used cooking oil). Must be > 0 and <= 10000.
        condition: Physical state of the item. One of: 'working',
            'consumable_active', 'damaged', 'broken', or 'end_of_life'.
        room_or_location: Room inside the home (e.g., 'kitchen', 'living_room',
            'bedroom', 'drawer', 'garage'). Defaults to 'general'.
        unit: Optional measurement unit (defaults to the catalog item's standard unit
            such as 'units', 'kg_per_week', or 'liters_per_month').
        notes: Optional short non-PII note about usage habits (e.g., 'kept plugged in all night').
        household_id: Opaque household identifier (defaults to 'default_home').
        tool_context: ADK runtime tool context injected automatically by the framework.

    Returns:
        A dictionary containing `status='success'`, the persisted `item` record
        (with `item_id`, `hazard_level`, `requires_adult_supervision`, and
        `estimated_annual_co2_kg`), and a quick `next_step_hint`. On invalid input,
        returns a structured `ToolErrorResponse` with explicit `recovery_instructions`
        and `valid_options`.
    """
    active_household = (
        str(tool_context.state.get("household_id", household_id))
        if tool_context is not None
        else household_id
    )

    canonical_item_type = resolve_item_alias(item_type)
    spec = find_catalog_item(canonical_item_type)

    # Validate category enum first with helpful guided recovery
    try:
        parsed_category = MaterialCategory(category.strip().lower())
    except ValueError:
        suggested = f" Did you mean category '{spec.category.value}'?" if spec else ""
        return ToolErrorResponse(
            error_code="INVALID_MATERIAL_CATEGORY",
            message=f"Unsupported material category '{category}'.{suggested}",
            recovery_instructions=(
                "Retry calling `register_household_item_to_inventory` using one of the exact "
                "values in `valid_options` for the `category` argument."
            ),
            valid_options=[c.value for c in MaterialCategory],
            retryable=True,
        ).model_dump(mode="json")

    if spec is None:
        # Offer semantic vector search suggestions so the LLM can recover immediately
        matches = get_knowledge_store().search(item_type, top_k=3)
        suggestions = [m["spec"].item_type for m in matches] or list_valid_item_types(
            parsed_category
        )
        return ToolErrorResponse(
            error_code="UNKNOWN_ITEM_TYPE",
            message=f"Item subtype '{item_type}' is not in the sustainability catalog.",
            recovery_instructions=(
                "Map the user's description to the closest canonical `item_type` from "
                "`valid_options` and retry `register_household_item_to_inventory`."
            ),
            valid_options=suggestions,
            retryable=True,
        ).model_dump(mode="json")

    if spec.category != parsed_category:
        return ToolErrorResponse(
            error_code="CATEGORY_MISMATCH",
            message=(
                f"Item '{spec.item_type}' belongs to category '{spec.category.value}', "
                f"not '{parsed_category.value}'."
            ),
            recovery_instructions=(
                f"Retry `register_household_item_to_inventory` with "
                f"category='{spec.category.value}' and item_type='{spec.item_type}'."
            ),
            valid_options=[spec.category.value],
            retryable=True,
        ).model_dump(mode="json")

    resolved_unit = unit.strip() if unit.strip() else spec.default_unit

    try:
        validated = RegisterHouseholdItemInput(
            household_id=active_household,
            category=parsed_category,
            item_type=spec.item_type,
            quantity=quantity,
            unit=resolved_unit,
            condition=ItemCondition(condition.strip().lower()),
            room_or_location=room_or_location.strip().lower() or "general",
            notes=notes.strip(),
        )
    except (ValidationError, ValueError) as exc:
        return ToolErrorResponse(
            error_code="INPUT_SCHEMA_VALIDATION_FAILED",
            message=f"Invalid parameters for registering household item: {exc}",
            recovery_instructions=(
                "Verify `quantity` is a positive number (<= 10000) and `condition` is one of "
                "['working', 'consumable_active', 'damaged', 'broken', 'end_of_life'], then retry."
            ),
            valid_options=[c.value for c in ItemCondition],
            retryable=True,
        ).model_dump(mode="json")

    # Elevate hazard level if an electronic, glass, bulb, or battery is broken/damaged
    effective_hazard = spec.hazard_level
    effective_supervision = spec.requires_adult_supervision
    if validated.condition in (ItemCondition.BROKEN, ItemCondition.DAMAGED):
        if spec.item_type in ("cfl_fluorescent_bulb", "lithium_ion_battery", "button_coin_battery"):
            effective_hazard = HazardLevel.CRITICAL
        elif effective_hazard == HazardLevel.LOW:
            effective_hazard = HazardLevel.HIGH
        effective_supervision = True

    estimated_co2 = round(spec.annual_co2_kg_per_unit * validated.quantity, 2)
    store = get_inventory_store()
    record = store.upsert_item(
        household_id=validated.household_id,
        category=validated.category,
        item_type=validated.item_type,
        quantity=validated.quantity,
        unit=validated.unit,
        condition=validated.condition,
        room_or_location=validated.room_or_location,
        hazard_level=effective_hazard,
        requires_adult_supervision=effective_supervision,
        estimated_annual_co2_kg=estimated_co2,
        notes=validated.notes,
    )

    if tool_context is not None:
        tool_context.state["household_id"] = validated.household_id
        tool_context.state["last_registered_item_id"] = record.item_id

    return RegisterHouseholdItemResponse(
        item=record,
        display_name_en=spec.display_name_en,
        display_name_pt=spec.display_name_pt,
        recommended_alternative=spec.recommended_alternative,
        safety_alert=(
            spec.child_safety_note
            if effective_hazard in (HazardLevel.HIGH, HazardLevel.CRITICAL)
            else None
        ),
    ).model_dump(mode="json")


def list_household_inventory_items(
    category: Literal[
        "", "electronics", "batteries", "glass", "light_bulbs", "organic_waste"
    ] = "",
    household_id: str = "default_home",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """List all household items currently tracked in the persistent sustainability inventory.

    Retrieves stored electronics, batteries/cells, glass items, light bulbs, and
    organic waste habits along with total annual CO2e footprint and hazardous item counts.

    Args:
        category: Optional category filter. Leave empty to list all 5 categories, or pass
            one of: 'electronics', 'batteries', 'glass', 'light_bulbs', 'organic_waste'.
        household_id: Opaque household identifier (defaults to 'default_home').
        tool_context: ADK runtime tool context injected automatically by the framework.

    Returns:
        An `InventoryListResponse` dictionary containing `total_entries`, `category_counts`,
        `hazardous_item_count`, `total_estimated_annual_co2_kg`, and the ordered `items` list.
        On an invalid category filter, returns a `ToolErrorResponse` with `valid_options`.
    """
    active_household = (
        str(tool_context.state.get("household_id", household_id))
        if tool_context is not None
        else household_id
    )

    parsed_category: MaterialCategory | None = None
    if category and category.strip():
        try:
            parsed_category = MaterialCategory(category.strip().lower())
        except ValueError:
            return ToolErrorResponse(
                error_code="INVALID_CATEGORY_FILTER",
                message=f"Cannot filter inventory by unknown category '{category}'.",
                recovery_instructions=(
                    "Call `list_household_inventory_items` with an empty category string to list "
                    "everything, or pass one of the exact values in `valid_options`."
                ),
                valid_options=[c.value for c in MaterialCategory],
                retryable=True,
            ).model_dump(mode="json")

    items = get_inventory_store().list_items(
        household_id=active_household,
        category=parsed_category,
    )
    category_counts: dict[str, int] = {}
    for item in items:
        category_counts[item.category.value] = category_counts.get(item.category.value, 0) + 1

    hazardous_count = sum(
        1 for item in items if item.hazard_level in (HazardLevel.HIGH, HazardLevel.CRITICAL)
    )
    total_co2 = round(sum(item.estimated_annual_co2_kg for item in items), 2)

    response = InventoryListResponse(
        household_id=active_household,
        total_entries=len(items),
        category_counts=category_counts,
        hazardous_item_count=hazardous_count,
        total_estimated_annual_co2_kg=total_co2,
        items=items,
    )
    return response.model_dump(mode="json")


def remove_household_item_from_inventory(
    item_id: str,
    reason: str = "disposed_or_replaced",
    household_id: str = "default_home",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Permanently remove an item from the household inventory (Human-in-the-Loop protected).

    Because deleting persisted household records is irreversible, this tool enforces
    an explicit ADK Human-in-the-Loop confirmation gate via `tool_context.request_confirmation()`
    before deleting the item from the database.

    Args:
        item_id: Unique inventory identifier (e.g., 'item_a1b2c3d4') obtained from
            `list_household_inventory_items`.
        reason: Brief non-PII reason for removal (e.g., 'recycled_at_ecopoint',
            'replaced_with_led', 'entered_by_mistake').
        household_id: Opaque household identifier (defaults to 'default_home').
        tool_context: ADK runtime ToolContext used to pause and verify human approval.

    Returns:
        - `status='pending_confirmation'` when awaiting explicit user approval.
        - `status='cancelled'` if the user declines the deletion.
        - `status='deleted'` once confirmed and permanently removed.
        - `ToolErrorResponse` with recovery instructions if `item_id` does not exist.
    """
    active_household = (
        str(tool_context.state.get("household_id", household_id))
        if tool_context is not None
        else household_id
    )

    store = get_inventory_store()
    existing = store.get_item(household_id=active_household, item_id=item_id.strip())
    if existing is None:
        current_items = store.list_items(household_id=active_household)
        return ToolErrorResponse(
            error_code="ITEM_ID_NOT_FOUND",
            message=f"No inventory item with ID '{item_id}' exists for household '{active_household}'.",
            recovery_instructions=(
                "First call `list_household_inventory_items` to inspect valid `item_id` values, "
                "then retry `remove_household_item_from_inventory` with an existing `item_id`."
            ),
            valid_options=[item.item_id for item in current_items],
            retryable=True,
        ).model_dump(mode="json")

    # Human-in-the-Loop confirmation gate before destructive mutation
    if tool_context is None:
        return RemoveHouseholdItemResponse(
            status="pending_confirmation",
            item_id=existing.item_id,
            item_type=existing.item_type,
            quantity=existing.quantity,
            reason=reason,
            message=(
                f"Human confirmation required before permanently removing "
                f"{existing.quantity:g} {existing.unit} of '{existing.item_type}' "
                f"(ID: {existing.item_id})."
            ),
        ).model_dump(mode="json")

    confirmation = getattr(tool_context, "tool_confirmation", None)
    if confirmation is None:
        tool_context.request_confirmation(
            hint=(
                f"Confirm permanent removal of {existing.quantity:g} {existing.unit} of "
                f"'{existing.item_type}' ({existing.room_or_location}) from your home inventory? "
                f"Reason: {reason}"
            ),
            payload={
                "action": "remove_household_item_from_inventory",
                "item_id": existing.item_id,
                "item_type": existing.item_type,
                "quantity": existing.quantity,
                "reason": reason,
            },
        )
        return RemoveHouseholdItemResponse(
            status="pending_confirmation",
            item_id=existing.item_id,
            item_type=existing.item_type,
            message="Paused for explicit human confirmation before deleting inventory item.",
        ).model_dump(mode="json")

    if not confirmation.confirmed:
        return RemoveHouseholdItemResponse(
            status="cancelled",
            item_id=existing.item_id,
            item_type=existing.item_type,
            message="Deletion cancelled by user; item remains safely in your home inventory.",
        ).model_dump(mode="json")

    store.delete_item(household_id=active_household, item_id=existing.item_id)
    return RemoveHouseholdItemResponse(
        status="deleted",
        item_id=existing.item_id,
        item_type=existing.item_type,
        reason=reason,
        message=f"Confirmed and removed '{existing.item_type}' ({existing.item_id}) from inventory.",
    ).model_dump(mode="json")
