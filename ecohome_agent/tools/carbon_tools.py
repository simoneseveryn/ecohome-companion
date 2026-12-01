"""Household carbon footprint accounting and sustainable swap simulation tools."""

from __future__ import annotations

from typing import Any

from google.adk.tools.tool_context import ToolContext
from pydantic import ValidationError

from ecohome_agent.data.sustainability_catalog import (
    find_catalog_item,
    list_valid_item_types,
    resolve_item_alias,
)
from ecohome_agent.memory.inventory_store import get_inventory_store, get_knowledge_store
from ecohome_agent.schemas.models import (
    CarbonFootprintBreakdown,
    CarbonFootprintReport,
    MaterialCategory,
    SwapSimulationInput,
    SwapSimulationResult,
    ToolErrorResponse,
)

# Educational conversion constants for friendly, relatable impact analogies
KG_CO2_PER_MATURE_TREE_PER_YEAR = 21.0
KG_CO2_PER_CAR_KM = 0.192


def calculate_household_carbon_footprint(
    household_id: str = "default_home",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Calculate total annual CO2e emissions and savings potential across the home inventory.

    Aggregates all registered household items across electronics, batteries/cells,
    glass, light bulbs, and organic waste, computes per-category CO2e shares,
    quantifies achievable CO2e reductions, and translates savings into friendly
    analogies (trees planted per year and car kilometers avoided) understandable
    by both a 10-year-old child and a senior citizen.

    Args:
        household_id: Opaque household identifier (defaults to 'default_home').
        tool_context: ADK runtime tool context injected automatically by the framework.

    Returns:
        A `CarbonFootprintReport` dictionary with `total_annual_co2_kg`,
        `total_potential_savings_kg`, `reduction_percent`, `equivalent_trees_planted_per_year`,
        `equivalent_car_km_avoided`, `category_breakdown`, and `priority_actions`.
        If the household inventory is empty, returns a guided `ToolErrorResponse`
        instructing the LLM to collect and register items first.
    """
    active_household = (
        str(tool_context.state.get("household_id", household_id))
        if tool_context is not None
        else household_id
    )

    items = get_inventory_store().list_items(household_id=active_household)
    if not items:
        return ToolErrorResponse(
            error_code="EMPTY_HOUSEHOLD_INVENTORY",
            message=f"Household '{active_household}' has no items registered yet.",
            recovery_instructions=(
                "Ask the user what electronics, batteries, glass containers, light bulbs, or "
                "organic kitchen scraps they use at home, register them using "
                "`register_household_item_to_inventory`, and then re-run "
                "`calculate_household_carbon_footprint`."
            ),
            valid_options=[c.value for c in MaterialCategory],
            retryable=True,
        ).model_dump(mode="json")

    by_category: dict[MaterialCategory, dict[str, Any]] = {}
    action_candidates: list[tuple[float, str]] = []

    total_co2 = 0.0
    total_savings = 0.0

    for item in items:
        spec = find_catalog_item(item.item_type)
        baseline = item.estimated_annual_co2_kg
        improved = (
            round(spec.improved_co2_kg_per_unit * item.quantity, 2)
            if spec is not None
            else round(baseline * 0.7, 2)
        )
        savings = max(round(baseline - improved, 2), 0.0)
        recommendation = (
            spec.recommended_alternative
            if spec is not None
            else f"Extend lifespan and properly recycle {item.item_type}."
        )

        total_co2 += baseline
        total_savings += savings

        bucket = by_category.setdefault(
            item.category,
            {
                "count": 0,
                "co2": 0.0,
                "savings": 0.0,
                "top_savings": -1.0,
                "top_rec": recommendation,
            },
        )
        bucket["count"] += 1
        bucket["co2"] += baseline
        bucket["savings"] += savings
        if savings > bucket["top_savings"]:
            bucket["top_savings"] = savings
            bucket["top_rec"] = recommendation

        action_candidates.append(
            (
                savings,
                f"[{item.category.value}] {item.item_type} ({item.quantity:g} {item.unit}): "
                f"save ~{savings:.1f} kg CO2e/yr — {recommendation}",
            )
        )

    total_co2 = round(total_co2, 2)
    total_savings = round(total_savings, 2)
    reduction_pct = round((total_savings / total_co2) * 100.0, 1) if total_co2 > 0 else 0.0

    breakdowns = [
        CarbonFootprintBreakdown(
            category=cat,
            item_count=data["count"],
            annual_co2_kg=round(data["co2"], 2),
            share_percent=round((data["co2"] / total_co2) * 100.0, 1) if total_co2 > 0 else 0.0,
            potential_annual_savings_kg=round(data["savings"], 2),
            top_recommendation=data["top_rec"],
        )
        for cat, data in sorted(by_category.items(), key=lambda kv: kv[1]["co2"], reverse=True)
    ]

    action_candidates.sort(key=lambda pair: pair[0], reverse=True)
    priority_actions = [desc for _, desc in action_candidates[:5]]

    report = CarbonFootprintReport(
        household_id=active_household,
        total_annual_co2_kg=total_co2,
        total_potential_savings_kg=total_savings,
        reduction_percent=reduction_pct,
        equivalent_trees_planted_per_year=round(total_savings / KG_CO2_PER_MATURE_TREE_PER_YEAR, 1),
        equivalent_car_km_avoided=round(total_savings / KG_CO2_PER_CAR_KM, 1),
        category_breakdown=breakdowns,
        priority_actions=priority_actions,
    )
    return report.model_dump(mode="json")


def simulate_sustainable_swap_co2_savings(
    current_item_type: str,
    quantity: float,
    horizon_years: int = 1,
) -> dict[str, Any]:
    """Simulate the CO2e emission reduction of adopting a more sustainable home habit or swap.

    Use this tool to show concrete before-and-after climate impact when swapping
    incandescent bulbs to LEDs, switching single-use alkaline batteries to NiMH
    rechargeables, composting kitchen organic waste, recycling cooking oil, or
    extending electronics lifespan.

    Args:
        current_item_type: Current catalog item subtype or bilingual alias
            (e.g., 'incandescent_bulb', 'alkaline_aa_aaa', 'food_scraps_weekly_kg',
            'laptop_computer', 'glass_containers', 'used_cooking_oil').
        quantity: Positive quantity of units (or kg/week for organic scraps,
            liters/month for cooking oil) being improved.
        horizon_years: Number of years (1 to 10) to project cumulative CO2e savings.

    Returns:
        A `SwapSimulationResult` dictionary containing baseline vs. improved kg CO2e,
        percentage reduction, equivalent trees planted, car km avoided, and practical steps.
        On invalid input or unknown item subtype, returns a guided `ToolErrorResponse`.
    """
    canonical = resolve_item_alias(current_item_type)
    spec = find_catalog_item(canonical)
    if spec is None:
        matches = get_knowledge_store().search(current_item_type, top_k=3)
        suggestions = [m["spec"].item_type for m in matches] or list_valid_item_types()
        return ToolErrorResponse(
            error_code="UNKNOWN_SWAP_ITEM_TYPE",
            message=f"Cannot simulate CO2 swap for unrecognized item '{current_item_type}'.",
            recovery_instructions=(
                "Select the closest canonical `current_item_type` from `valid_options` and "
                "retry `simulate_sustainable_swap_co2_savings`."
            ),
            valid_options=suggestions,
            retryable=True,
        ).model_dump(mode="json")

    try:
        validated = SwapSimulationInput(
            current_item_type=spec.item_type,
            quantity=quantity,
            horizon_years=horizon_years,
        )
    except ValidationError as exc:
        return ToolErrorResponse(
            error_code="INVALID_SIMULATION_PARAMETERS",
            message=f"Invalid simulation arguments: {exc}",
            recovery_instructions=(
                "Ensure `quantity` is > 0 and <= 10000, and `horizon_years` is an integer "
                "between 1 and 10, then retry."
            ),
            valid_options=["horizon_years: 1..10"],
            retryable=True,
        ).model_dump(mode="json")

    baseline = round(spec.annual_co2_kg_per_unit * validated.quantity * validated.horizon_years, 2)
    improved = round(spec.improved_co2_kg_per_unit * validated.quantity * validated.horizon_years, 2)
    saved = max(round(baseline - improved, 2), 0.0)
    savings_pct = round((saved / baseline) * 100.0, 1) if baseline > 0 else 0.0

    result = SwapSimulationResult(
        current_item_type=spec.item_type,
        recommended_alternative=spec.recommended_alternative,
        quantity=validated.quantity,
        horizon_years=validated.horizon_years,
        baseline_co2_kg=baseline,
        improved_co2_kg=improved,
        co2_saved_kg=saved,
        savings_percent=savings_pct,
        equivalent_trees_planted=round(saved / KG_CO2_PER_MATURE_TREE_PER_YEAR, 1),
        equivalent_car_km_avoided=round(saved / KG_CO2_PER_CAR_KM, 1),
        practical_steps=list(spec.reuse_tips),
    )
    return result.model_dump(mode="json")
