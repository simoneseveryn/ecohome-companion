"""Safe disposal, reuse protocol retrieval, and HITL-protected hazardous drop-off planning."""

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
    DisposalProtocolResponse,
    HazardLevel,
    HazardousDropoffPlanInput,
    HazardousDropoffPlanResponse,
    ToolErrorResponse,
)


def lookup_safe_disposal_and_reuse_protocol(
    item_query: str,
    language: str = "pt-BR",
) -> dict[str, Any]:
    """Look up safe reuse, lifespan extension, and hazardous/recyclable disposal instructions.

    Uses exact catalog lookup first and falls back to semantic vector retrieval over
    the sustainability knowledge base (local TF-IDF vector store or Vertex AI Search).
    Always returns critical 'never_do' safety prohibitions, practical reuse ideas,
    child-specific safety reminders, and senior-friendly handling guidance.

    Args:
        item_query: Material or item description in Portuguese or English (e.g.,
            'cfl_fluorescent_bulb', 'lâmpada fluorescente', 'bateria de lítio',
            'pilha AA', 'vidro quebrado', 'óleo de cozinha', 'celular velho').
        language: Preferred display language ('pt-BR' or 'en'). Defaults to 'pt-BR'.

    Returns:
        A `DisposalProtocolResponse` dictionary with `hazard_level`,
        `requires_adult_supervision`, `never_do`, `reuse_and_extend_life_tips`,
        `safe_disposal_steps`, `dropoff_channel_type`, `child_safety_note`, and
        `senior_accessibility_note`. Returns a guided `ToolErrorResponse` if no
        relevant sustainability topic can be matched.
    """
    cleaned = item_query.strip()
    if not cleaned:
        return ToolErrorResponse(
            error_code="EMPTY_ITEM_QUERY",
            message="The `item_query` argument cannot be empty.",
            recovery_instructions=(
                "Pass the specific household material or item the user asked about "
                "(e.g., 'alkaline_aa_aaa', 'cfl_fluorescent_bulb', 'glass_containers')."
            ),
            valid_options=list_valid_item_types(),
            retryable=True,
        ).model_dump(mode="json")

    spec = find_catalog_item(cleaned)
    retrieval_source = "exact_catalog_match"
    if spec is None:
        matches = get_knowledge_store().search(cleaned, top_k=3)
        if not matches:
            return ToolErrorResponse(
                error_code="NO_PROTOCOL_MATCH",
                message=f"Could not find a sustainability disposal protocol matching '{item_query}'.",
                recovery_instructions=(
                    "Clarify which of the 5 supported home categories the item fits "
                    "(electronics, batteries, glass, light bulbs, organic waste) and retry "
                    "using one of the canonical item types in `valid_options`."
                ),
                valid_options=list_valid_item_types(),
                retryable=True,
            ).model_dump(mode="json")
        spec = matches[0]["spec"]
        retrieval_source = str(matches[0]["source"])

    display_name = spec.display_name_pt if language.lower().startswith("pt") else spec.display_name_en
    response = DisposalProtocolResponse(
        category=spec.category,
        item_type=spec.item_type,
        display_name=display_name,
        hazard_level=spec.hazard_level,
        requires_adult_supervision=spec.requires_adult_supervision,
        never_do=list(spec.never_do),
        reuse_and_extend_life_tips=list(spec.reuse_tips),
        safe_disposal_steps=list(spec.safe_disposal_steps),
        dropoff_channel_type=spec.dropoff_channel_type,
        child_safety_note=spec.child_safety_note,
        senior_accessibility_note=spec.senior_accessibility_note,
    )
    payload = response.model_dump(mode="json")
    payload["retrieval_source"] = retrieval_source
    return payload


def schedule_hazardous_waste_dropoff_plan(
    item_types: list[str],
    planned_date: str,
    adult_responsible: bool,
    household_id: str = "default_home",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Create and persist a safe packing & drop-off plan for hazardous household items (HITL gated).

    Handles high-risk household items such as lithium-ion batteries, button cells,
    mercury-containing CFL fluorescent bulbs, broken glass, or e-waste. Enforces TWO
    safety gates:
    1. Rejects scheduling if hazardous items are included without `adult_responsible=True`.
    2. Pauses execution via ADK `tool_context.request_confirmation()` so a human adult
       explicitly verifies the packing safety checklist before finalizing the schedule.

    Args:
        item_types: Non-empty list of item subtypes to pack for drop-off (e.g.,
            ['lithium_ion_battery', 'cfl_fluorescent_bulb', 'alkaline_aa_aaa']).
        planned_date: Target drop-off date in ISO format `YYYY-MM-DD` (e.g., '2026-12-15').
        adult_responsible: Must be `True` confirming an adult (18+) will supervise
            safe packing and drop-off transport.
        household_id: Opaque household identifier (defaults to 'default_home').
        tool_context: ADK runtime ToolContext for Human-in-the-Loop confirmation.

    Returns:
        A `HazardousDropoffPlanResponse` dictionary with status `'pending_confirmation'`,
        `'scheduled'`, or `'cancelled'`, along with item-specific `packing_checklist`
        and `safety_warnings`. Returns a guided `ToolErrorResponse` on invalid inputs
        or missing adult responsibility.
    """
    active_household = (
        str(tool_context.state.get("household_id", household_id))
        if tool_context is not None
        else household_id
    )

    canonical_items: list[str] = []
    unknown_items: list[str] = []
    requires_adult = False
    packing_checklist: list[str] = []
    safety_warnings: list[str] = []

    for raw in item_types:
        key = resolve_item_alias(raw)
        spec = find_catalog_item(key)
        if spec is None:
            unknown_items.append(raw)
            continue
        canonical_items.append(spec.item_type)
        if spec.requires_adult_supervision or spec.hazard_level in (
            HazardLevel.HIGH,
            HazardLevel.CRITICAL,
        ):
            requires_adult = True
        packing_checklist.append(
            f"{spec.display_name_en}: {spec.safe_disposal_steps[0]}"
        )
        safety_warnings.extend(spec.never_do[:1])

    if unknown_items:
        return ToolErrorResponse(
            error_code="UNKNOWN_HAZARDOUS_ITEM_TYPES",
            message=f"Unrecognized item types in drop-off list: {unknown_items}.",
            recovery_instructions=(
                "Replace unrecognized names with valid canonical item types from "
                "`valid_options` and retry `schedule_hazardous_waste_dropoff_plan`."
            ),
            valid_options=list_valid_item_types(),
            retryable=True,
        ).model_dump(mode="json")

    try:
        validated = HazardousDropoffPlanInput(
            household_id=active_household,
            item_types=canonical_items,
            planned_date=planned_date.strip(),
            adult_responsible=adult_responsible,
        )
    except ValidationError as exc:
        return ToolErrorResponse(
            error_code="INVALID_DROPOFF_PLAN_INPUT",
            message=f"Invalid drop-off plan parameters: {exc}",
            recovery_instructions=(
                "Ensure `planned_date` uses YYYY-MM-DD format and `item_types` is a non-empty "
                "list of canonical catalog items, then retry."
            ),
            valid_options=["YYYY-MM-DD (e.g., 2026-12-15)"],
            retryable=True,
        ).model_dump(mode="json")

    if requires_adult and not validated.adult_responsible:
        return ToolErrorResponse(
            error_code="ADULT_SUPERVISION_REQUIRED",
            message=(
                "One or more selected items (such as batteries, fluorescent bulbs, or broken glass) "
                "require adult supervision for safe packing and drop-off."
            ),
            recovery_instructions=(
                "Politely remind the user that an adult (18+) must handle packing and drop-off "
                "for these items. Only retry `schedule_hazardous_waste_dropoff_plan` with "
                "`adult_responsible=True` once an adult confirms responsibility."
            ),
            valid_options=["adult_responsible=True"],
            retryable=True,
        ).model_dump(mode="json")

    # Deduplicate safety warnings while preserving order
    unique_warnings = list(dict.fromkeys(safety_warnings))

    # Human-in-the-Loop confirmation pause before committing hazardous plan
    if tool_context is None:
        return HazardousDropoffPlanResponse(
            status="pending_confirmation",
            planned_date=validated.planned_date,
            item_types=validated.item_types,
            packing_checklist=packing_checklist,
            safety_warnings=unique_warnings,
            message=(
                "Adult human confirmation required before finalizing hazardous waste drop-off "
                f"plan for {validated.planned_date}."
            ),
        ).model_dump(mode="json")

    confirmation = getattr(tool_context, "tool_confirmation", None)
    if confirmation is None:
        tool_context.request_confirmation(
            hint=(
                f"Please confirm that an adult has reviewed the safety packing rules for "
                f"{', '.join(validated.item_types)} and approves scheduling drop-off on "
                f"{validated.planned_date}."
            ),
            payload={
                "action": "schedule_hazardous_waste_dropoff_plan",
                "planned_date": validated.planned_date,
                "item_types": validated.item_types,
                "safety_warnings": unique_warnings,
            },
        )
        return HazardousDropoffPlanResponse(
            status="pending_confirmation",
            planned_date=validated.planned_date,
            item_types=validated.item_types,
            packing_checklist=packing_checklist,
            safety_warnings=unique_warnings,
            message="Paused awaiting explicit human confirmation of hazardous handling safety checklist.",
        ).model_dump(mode="json")

    if not confirmation.confirmed:
        return HazardousDropoffPlanResponse(
            status="cancelled",
            planned_date=validated.planned_date,
            item_types=validated.item_types,
            packing_checklist=packing_checklist,
            safety_warnings=unique_warnings,
            message="Hazardous waste drop-off plan was cancelled by the user.",
        ).model_dump(mode="json")

    plan_id = get_inventory_store().save_dropoff_plan(
        household_id=validated.household_id,
        planned_date=validated.planned_date,
        item_types=validated.item_types,
        adult_responsible=validated.adult_responsible,
        packing_checklist=packing_checklist,
    )
    return HazardousDropoffPlanResponse(
        status="scheduled",
        plan_id=plan_id,
        planned_date=validated.planned_date,
        item_types=validated.item_types,
        packing_checklist=packing_checklist,
        safety_warnings=unique_warnings,
        message=f"Hazardous drop-off plan {plan_id} confirmed and saved for {validated.planned_date}.",
    ).model_dump(mode="json")
