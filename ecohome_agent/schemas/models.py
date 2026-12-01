"""Strict Pydantic v2 schemas validating all EcoHome Companion tool inputs and outputs.

Every tool and structured specialist agent validates arguments and outputs against
these models, generating explicit JSON Schemas that constrain LLM tool calls and
provide clear, structured error recovery payloads.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MaterialCategory(StrEnum):
    """Supported household sustainability material categories."""

    ELECTRONICS = "electronics"
    BATTERIES = "batteries"
    GLASS = "glass"
    LIGHT_BULBS = "light_bulbs"
    ORGANIC_WASTE = "organic_waste"


class ItemCondition(StrEnum):
    """Current physical or operational state of a household item."""

    WORKING = "working"
    CONSUMABLE_ACTIVE = "consumable_active"
    DAMAGED = "damaged"
    BROKEN = "broken"
    END_OF_LIFE = "end_of_life"


class HazardLevel(StrEnum):
    """Physical or environmental risk level when handling or disposing of an item."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class AgeGroup(StrEnum):
    """Accessibility communication profile from children (10+) to seniors (65+)."""

    CHILD = "child"
    ADULT = "adult"
    SENIOR = "senior"


class LanguageCode(StrEnum):
    """Supported conversational languages."""

    EN = "en"
    PT_BR = "pt-BR"


class ToolErrorResponse(BaseModel):
    """Guided error payload returned to the LLM with explicit recovery instructions."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["error"] = "error"
    error_code: str = Field(..., description="Machine-readable error category identifier.")
    message: str = Field(..., description="Human-readable summary of what failed.")
    recovery_instructions: str = Field(
        ...,
        description="Concrete step-by-step guidance telling the LLM how to fix and retry the call.",
    )
    valid_options: list[str] = Field(
        default_factory=list,
        description="Enumerated valid values or alternatives when input validation fails.",
    )
    retryable: bool = Field(
        default=True,
        description="Whether the LLM should correct parameters and retry this tool call.",
    )


class RegisterHouseholdItemInput(BaseModel):
    """Validated input schema for adding or updating an item in the household inventory."""

    model_config = ConfigDict(extra="forbid")

    household_id: str = Field(
        default="default_home",
        min_length=1,
        max_length=64,
        description="Opaque identifier for the household (never store personal names or addresses).",
    )
    category: MaterialCategory = Field(
        ...,
        description=(
            "Material category: 'electronics', 'batteries', 'glass', "
            "'light_bulbs', or 'organic_waste'."
        ),
    )
    item_type: str = Field(
        ...,
        min_length=2,
        max_length=80,
        description=(
            "Specific item subtype such as 'smartphone', 'alkaline_aa_aaa', "
            "'lithium_ion_battery', 'glass_jars', 'cfl_fluorescent_bulb', "
            "'incandescent_bulb', 'led_bulb', or 'food_scraps_weekly_kg'."
        ),
    )
    quantity: float = Field(
        ...,
        gt=0,
        le=10000,
        description="Quantity of items (units, or kg/week for organic waste).",
    )
    unit: str = Field(
        default="units",
        min_length=1,
        max_length=24,
        description="Measurement unit, e.g., 'units', 'kg_per_week', 'liters_per_month'.",
    )
    condition: ItemCondition = Field(
        default=ItemCondition.WORKING,
        description="Physical condition: 'working', 'consumable_active', 'damaged', 'broken', or 'end_of_life'.",
    )
    room_or_location: str = Field(
        default="general",
        max_length=48,
        description="Room inside the home (e.g., 'kitchen', 'living_room', 'drawer', 'garage').",
    )
    notes: str = Field(
        default="",
        max_length=240,
        description="Optional non-PII usage note (e.g., 'left on standby overnight').",
    )

    @field_validator("item_type")
    @classmethod
    def normalize_item_type(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "_").replace("-", "_")


class HouseholdItemRecord(BaseModel):
    """Persistent representation of a single household inventory item."""

    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(..., description="Unique inventory item identifier.")
    household_id: str = Field(..., description="Household scope identifier.")
    category: MaterialCategory = Field(..., description="Material category.")
    item_type: str = Field(..., description="Normalized catalog item subtype.")
    quantity: float = Field(..., gt=0, description="Quantity in the specified unit.")
    unit: str = Field(..., description="Measurement unit.")
    condition: ItemCondition = Field(..., description="Current item condition.")
    room_or_location: str = Field(..., description="Room or area in the home.")
    hazard_level: HazardLevel = Field(..., description="Assessed handling/disposal hazard level.")
    requires_adult_supervision: bool = Field(
        ...,
        description="True if children under 15 must ask an adult before handling.",
    )
    estimated_annual_co2_kg: float = Field(
        ...,
        ge=0.0,
        description="Estimated annual carbon footprint in kg CO2e for this entry.",
    )
    notes: str = Field(default="", description="Optional sanitized usage notes.")
    updated_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat(),
        description="UTC ISO-8601 timestamp of last update.",
    )


class RegisterHouseholdItemResponse(BaseModel):
    """Structured output returned after registering or updating a household item."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    item: HouseholdItemRecord
    display_name_en: str
    display_name_pt: str
    recommended_alternative: str
    safety_alert: str | None = None


class RemoveHouseholdItemResponse(BaseModel):
    """Structured output for HITL-protected household inventory item removal."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["pending_confirmation", "cancelled", "deleted"]
    item_id: str
    item_type: str
    quantity: float | None = None
    reason: str | None = None
    message: str


class InventoryListResponse(BaseModel):
    """Structured response listing all tracked items in a household."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    household_id: str
    total_entries: int = Field(..., ge=0)
    category_counts: dict[str, int] = Field(default_factory=dict)
    hazardous_item_count: int = Field(..., ge=0)
    total_estimated_annual_co2_kg: float = Field(..., ge=0.0)
    items: list[HouseholdItemRecord] = Field(default_factory=list)


class CarbonFootprintBreakdown(BaseModel):
    """Per-category carbon footprint contribution and top optimization opportunity."""

    model_config = ConfigDict(extra="forbid")

    category: MaterialCategory
    item_count: int = Field(..., ge=0)
    annual_co2_kg: float = Field(..., ge=0.0)
    share_percent: float = Field(..., ge=0.0, le=100.0)
    potential_annual_savings_kg: float = Field(..., ge=0.0)
    top_recommendation: str


class CarbonFootprintReport(BaseModel):
    """Comprehensive household CO2e footprint audit with relatable analogies."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    household_id: str
    total_annual_co2_kg: float = Field(..., ge=0.0)
    total_potential_savings_kg: float = Field(..., ge=0.0)
    reduction_percent: float = Field(..., ge=0.0, le=100.0)
    equivalent_trees_planted_per_year: float = Field(
        ...,
        ge=0.0,
        description="Relatable analogy: mature trees needed for 1 year to absorb saved CO2e (~21 kg/tree/yr).",
    )
    equivalent_car_km_avoided: float = Field(
        ...,
        ge=0.0,
        description="Relatable analogy: gasoline car kilometers avoided (~0.192 kg CO2e/km).",
    )
    category_breakdown: list[CarbonFootprintBreakdown] = Field(default_factory=list)
    priority_actions: list[str] = Field(default_factory=list)


class SwapSimulationInput(BaseModel):
    """Validated input for simulating a sustainable habit or product swap."""

    model_config = ConfigDict(extra="forbid")

    current_item_type: str = Field(
        ...,
        min_length=2,
        max_length=80,
        description="Catalog item subtype currently used (e.g., 'incandescent_bulb', 'alkaline_aa_aaa', 'food_scraps_weekly_kg').",
    )
    quantity: float = Field(
        ...,
        gt=0,
        le=10000,
        description="Number of units or kg/week being swapped or improved.",
    )
    horizon_years: int = Field(
        default=1,
        ge=1,
        le=10,
        description="Projection horizon in years (1 to 10).",
    )


class SwapSimulationResult(BaseModel):
    """Quantified before-vs-after CO2e simulation result for a sustainable change."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    current_item_type: str
    recommended_alternative: str
    quantity: float
    horizon_years: int
    baseline_co2_kg: float = Field(..., ge=0.0)
    improved_co2_kg: float = Field(..., ge=0.0)
    co2_saved_kg: float = Field(..., ge=0.0)
    savings_percent: float = Field(..., ge=0.0, le=100.0)
    equivalent_trees_planted: float = Field(..., ge=0.0)
    equivalent_car_km_avoided: float = Field(..., ge=0.0)
    practical_steps: list[str] = Field(default_factory=list)


class DisposalProtocolResponse(BaseModel):
    """Detailed safe reuse, repair, and disposal protocol for a household material."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    category: MaterialCategory
    item_type: str
    display_name: str
    hazard_level: HazardLevel
    requires_adult_supervision: bool
    never_do: list[str] = Field(..., description="Critical prohibitions to prevent harm or pollution.")
    reuse_and_extend_life_tips: list[str] = Field(..., description="Actionable ways to reuse before discarding.")
    safe_disposal_steps: list[str] = Field(..., description="Ordered safe handling and drop-off steps.")
    dropoff_channel_type: str = Field(
        ...,
        description="General category of authorized drop-off location (never fabricates fake street addresses).",
    )
    child_safety_note: str
    senior_accessibility_note: str
    retrieval_source: str = Field(
        default="exact_catalog_match",
        description="Provenance of the retrieved protocol (exact_catalog_match, vertex_ai_search, or local_tfidf_vector_store).",
    )


class HazardousDropoffPlanInput(BaseModel):
    """Input schema for scheduling a hazardous household waste drop-off plan (HITL gated)."""

    model_config = ConfigDict(extra="forbid")

    household_id: str = Field(default="default_home", min_length=1, max_length=64)
    item_types: list[str] = Field(
        ...,
        min_length=1,
        max_length=20,
        description="List of hazardous item subtypes to prepare for drop-off (e.g., ['lithium_ion_battery', 'cfl_fluorescent_bulb']).",
    )
    planned_date: str = Field(
        ...,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="Target drop-off date in YYYY-MM-DD format.",
    )
    adult_responsible: bool = Field(
        ...,
        description="True if an adult (18+) will supervise packing and transport.",
    )


class HazardousDropoffPlanResponse(BaseModel):
    """Result of a Human-in-the-Loop hazardous drop-off planning action."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["scheduled", "pending_confirmation", "cancelled"]
    plan_id: str | None = None
    planned_date: str
    item_types: list[str]
    packing_checklist: list[str] = Field(default_factory=list)
    safety_warnings: list[str] = Field(default_factory=list)
    message: str


class AccessibilityProfile(BaseModel):
    """User communication and accessibility profile persisted across turns."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    household_id: str = Field(default="default_home")
    age_group: AgeGroup = Field(..., description="'child' (10-14), 'adult' (15-64), or 'senior' (65+).")
    language: LanguageCode = Field(default=LanguageCode.PT_BR)
    reading_level: Literal["simple_gamified", "standard_practical", "clear_step_by_step"]
    safety_supervision_mode: bool = Field(
        ...,
        description="True when extra physical safety reminders or adult supervision checks are active.",
    )
    tone_guidelines: list[str] = Field(default_factory=list)


class EcoActionStep(BaseModel):
    """Single actionable sustainability step adapted to the user's age group."""

    model_config = ConfigDict(extra="forbid")

    step_number: int = Field(..., ge=1)
    title: str
    description: str
    category: MaterialCategory
    estimated_co2_saved_kg_year: float = Field(..., ge=0.0)
    difficulty: Literal["easy", "medium", "weekend_project"]
    safety_reminder: str | None = None


class AgeAdaptedEcoActionPlan(BaseModel):
    """Personalized, age-inclusive household sustainability action checklist."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    household_id: str
    age_group: AgeGroup
    language: LanguageCode
    headline: str
    encouragement_note: str
    total_estimated_co2_saved_kg_year: float = Field(..., ge=0.0)
    steps: list[EcoActionStep] = Field(default_factory=list)


class CarbonAuditStructuredOutput(BaseModel):
    """Structured pipeline contract schema for the Carbon Auditor stage output."""

    model_config = ConfigDict(extra="forbid")

    total_annual_co2_kg: float = Field(..., ge=0.0)
    top_emission_sources: list[str] = Field(default_factory=list)
    highest_impact_swaps: list[str] = Field(default_factory=list)
    potential_savings_kg_year: float = Field(..., ge=0.0)
    analogy_summary: str


class SafetyProtocolStructuredOutput(BaseModel):
    """Structured pipeline contract schema for the Disposal & Safety Specialist stage output."""

    model_config = ConfigDict(extra="forbid")

    hazardous_items_detected: list[str] = Field(default_factory=list)
    requires_adult_supervision: bool = False
    critical_warnings: list[str] = Field(default_factory=list)
    reuse_opportunities: list[str] = Field(default_factory=list)
    safe_disposal_summary: list[str] = Field(default_factory=list)


def export_all_tool_json_schemas() -> dict[str, dict[str, Any]]:
    """Export JSON Schemas for all public tool input/output and pipeline contract models."""
    models: list[type[BaseModel]] = [
        RegisterHouseholdItemInput,
        RegisterHouseholdItemResponse,
        RemoveHouseholdItemResponse,
        HouseholdItemRecord,
        InventoryListResponse,
        CarbonFootprintReport,
        SwapSimulationInput,
        SwapSimulationResult,
        DisposalProtocolResponse,
        HazardousDropoffPlanInput,
        HazardousDropoffPlanResponse,
        AccessibilityProfile,
        AgeAdaptedEcoActionPlan,
        CarbonAuditStructuredOutput,
        SafetyProtocolStructuredOutput,
        ToolErrorResponse,
    ]
    return {model.__name__: model.model_json_schema() for model in models}
