"""Tests covering household inventory CRUD, CO2 accounting, swaps, disposal, and age checklists."""

from __future__ import annotations

from ecohome_agent.tools import (
    calculate_household_carbon_footprint,
    generate_age_adapted_eco_action_checklist,
    list_household_inventory_items,
    lookup_safe_disposal_and_reuse_protocol,
    register_household_item_to_inventory,
    set_household_accessibility_profile,
    simulate_sustainable_swap_co2_savings,
)


def test_full_five_pillar_household_inventory_and_carbon_audit(
    isolated_inventory_store,
) -> None:
    """Register items across all 5 household pillars and verify CO2 calculations and analogies."""
    home = "family_silva"

    entries = [
        ("electronics", "laptop_computer", 1, "working", "office"),
        ("batteries", "alkaline_aa_aaa", 12, "consumable_active", "living_room"),
        ("glass", "glass_containers", 10, "working", "kitchen"),
        ("light_bulbs", "incandescent_bulb", 6, "working", "hallway"),
        ("organic_waste", "food_scraps_weekly_kg", 3.5, "consumable_active", "kitchen"),
    ]
    for cat, item, qty, cond, room in entries:
        res = register_household_item_to_inventory(
            category=cat,
            item_type=item,
            quantity=qty,
            condition=cond,
            room_or_location=room,
            household_id=home,
        )
        assert res["status"] == "success"

    listed = list_household_inventory_items(household_id=home)
    assert listed["status"] == "success"
    assert listed["total_entries"] == 5
    assert listed["hazardous_item_count"] >= 1
    assert listed["total_estimated_annual_co2_kg"] > 400.0

    report = calculate_household_carbon_footprint(household_id=home)
    assert report["status"] == "success"
    assert report["total_potential_savings_kg"] > 300.0
    assert report["equivalent_trees_planted_per_year"] > 10.0
    assert report["equivalent_car_km_avoided"] > 1000.0
    assert len(report["category_breakdown"]) == 5


def test_bilingual_aliases_and_disposal_protocols() -> None:
    """Verify Portuguese and English queries resolve safe disposal & reuse protocols."""
    cfl = lookup_safe_disposal_and_reuse_protocol("lâmpada fluorescente", language="pt-BR")
    assert cfl["status"] == "success"
    assert cfl["item_type"] == "cfl_fluorescent_bulb"
    assert cfl["hazard_level"] == "critical"
    assert cfl["requires_adult_supervision"] is True
    assert any("mercury" in rule.lower() for rule in cfl["never_do"])

    oil = lookup_safe_disposal_and_reuse_protocol("óleo de cozinha", language="pt-BR")
    assert oil["status"] == "success"
    assert oil["item_type"] == "used_cooking_oil"

    glass = lookup_safe_disposal_and_reuse_protocol("vidro quebrado", language="pt-BR")
    assert glass["status"] == "success"
    assert glass["item_type"] == "broken_glass_and_mirrors"
    assert glass["requires_adult_supervision"] is True


def test_swap_simulation_co2_math() -> None:
    """Verify multi-year LED swap CO2e reduction calculations."""
    sim = simulate_sustainable_swap_co2_savings(
        current_item_type="incandescent_bulb",
        quantity=5,
        horizon_years=3,
    )
    assert sim["status"] == "success"
    assert sim["baseline_co2_kg"] == 390.0
    assert sim["improved_co2_kg"] == 58.5
    assert sim["co2_saved_kg"] == 331.5
    assert sim["savings_percent"] == 85.0
    assert sim["equivalent_trees_planted"] > 15.0


def test_age_adapted_checklists_for_child_and_senior(isolated_inventory_store) -> None:
    """Verify child (10+) and senior (65+) profiles produce distinct inclusive guidance."""
    home = "multigen_home"
    register_household_item_to_inventory(
        category="light_bulbs",
        item_type="cfl_fluorescent_bulb",
        quantity=4,
        household_id=home,
    )
    register_household_item_to_inventory(
        category="organic_waste",
        item_type="food_scraps_weekly_kg",
        quantity=2.0,
        household_id=home,
    )

    # Child 10+ mode
    child_prof = set_household_accessibility_profile(
        age_group="child",
        language="pt-BR",
        household_id=home,
    )
    assert child_prof["reading_level"] == "simple_gamified"
    assert child_prof["safety_supervision_mode"] is True

    child_plan = generate_age_adapted_eco_action_checklist(household_id=home)
    assert child_plan["status"] == "success"
    assert child_plan["age_group"] == "child"
    assert "Missões" in child_plan["headline"]
    assert any("adult" in (s["safety_reminder"] or "").lower() for s in child_plan["steps"])

    # Senior 65+ mode
    senior_prof = set_household_accessibility_profile(
        age_group="senior",
        language="en",
        household_id=home,
    )
    assert senior_prof["reading_level"] == "clear_step_by_step"
    senior_plan = generate_age_adapted_eco_action_checklist(household_id=home)
    assert senior_plan["age_group"] == "senior"
    assert senior_plan["language"] == "en"
    assert any(s["step_number"] == 1 for s in senior_plan["steps"])
