"""Domain-specific, schema-validated ADK tools for EcoHome Companion."""

from ecohome_agent.tools.accessibility_tools import (
    generate_age_adapted_eco_action_checklist,
    set_household_accessibility_profile,
)
from ecohome_agent.tools.carbon_tools import (
    calculate_household_carbon_footprint,
    simulate_sustainable_swap_co2_savings,
)
from ecohome_agent.tools.guidance_tools import (
    lookup_safe_disposal_and_reuse_protocol,
    schedule_hazardous_waste_dropoff_plan,
)
from ecohome_agent.tools.inventory_tools import (
    list_household_inventory_items,
    register_household_item_to_inventory,
    remove_household_item_from_inventory,
)

__all__ = [
    "calculate_household_carbon_footprint",
    "generate_age_adapted_eco_action_checklist",
    "list_household_inventory_items",
    "lookup_safe_disposal_and_reuse_protocol",
    "register_household_item_to_inventory",
    "remove_household_item_from_inventory",
    "schedule_hazardous_waste_dropoff_plan",
    "set_household_accessibility_profile",
    "simulate_sustainable_swap_co2_savings",
]
