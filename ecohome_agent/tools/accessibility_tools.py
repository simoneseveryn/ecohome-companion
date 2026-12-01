"""Inclusive accessibility profile & age-adapted sustainability checklist tools (ages 10 to senior)."""

from __future__ import annotations

from typing import Any, Literal

from google.adk.tools.tool_context import ToolContext

from ecohome_agent.data.sustainability_catalog import find_catalog_item
from ecohome_agent.memory.inventory_store import get_inventory_store
from ecohome_agent.schemas.models import (
    AccessibilityProfile,
    AgeAdaptedEcoActionPlan,
    AgeGroup,
    EcoActionStep,
    HazardLevel,
    LanguageCode,
    ToolErrorResponse,
)

_AGE_GROUP_POLICIES: dict[AgeGroup, dict[str, Any]] = {
    AgeGroup.CHILD: {
        "reading_level": "simple_gamified",
        "safety_supervision_mode": True,
        "tone_guidelines": [
            "Use playful, encouraging eco-explorer language suitable for ages 10-14.",
            "Keep sentences short and turn sustainable habits into fun weekly 'Eco Missions'.",
            "Explain CO2 savings using trees planted, soccer fields, or bike rides instead of jargon.",
            "SAFETY MANDATE: Always remind the child to ask an adult before touching batteries, fluorescent light bulbs, broken glass, cooking oil, or wall outlets.",
        ],
    },
    AgeGroup.ADULT: {
        "reading_level": "standard_practical",
        "safety_supervision_mode": False,
        "tone_guidelines": [
            "Use friendly, practical, action-oriented language.",
            "Highlight measurable annual kg CO2e reductions, cost savings, and reuse ROI.",
            "Provide concrete recycling and reverse-logistics steps with clear hazard callouts.",
        ],
    },
    AgeGroup.SENIOR: {
        "reading_level": "clear_step_by_step",
        "safety_supervision_mode": True,
        "tone_guidelines": [
            "Use warm, respectful, calm language with zero technical jargon or clutter.",
            "Structure instructions as short, clearly numbered step-by-step lists.",
            "SAFETY & ERGONOMICS: Prioritize fall prevention (no unstable stools/ladders for bulbs), light loads (avoid carrying heavy bags of glass/wet organics), and easy-to-read labels.",
        ],
    },
}


def set_household_accessibility_profile(
    age_group: Literal["child", "adult", "senior"],
    language: Literal["pt-BR", "en"] = "pt-BR",
    household_id: str = "default_home",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Configure and persist the user's inclusive accessibility profile (child 10+, adult, or senior).

    Call this tool as soon as you learn the user's age bracket or preferred language
    so every agent in the workflow adapts reading complexity, tone, analogies, and
    physical safety reminders automatically across sessions.

    Args:
        age_group: User age group. Must be one of: 'child' (ages 10-14),
            'adult' (ages 15-64), or 'senior' (ages 65+).
        language: Preferred conversation language: 'pt-BR' (Brazilian Portuguese)
            or 'en' (English). Defaults to 'pt-BR'.
        household_id: Opaque household identifier (defaults to 'default_home').
        tool_context: ADK runtime tool context injected automatically by the framework.

    Returns:
        A persisted `AccessibilityProfile` dictionary with `reading_level`,
        `safety_supervision_mode`, and `tone_guidelines`. Returns a guided
        `ToolErrorResponse` if `age_group` or `language` is invalid.
    """
    active_household = (
        str(tool_context.state.get("household_id", household_id))
        if tool_context is not None
        else household_id
    )

    try:
        parsed_age = AgeGroup(age_group.strip().lower())
    except ValueError:
        return ToolErrorResponse(
            error_code="INVALID_AGE_GROUP",
            message=f"Unsupported age_group '{age_group}'.",
            recovery_instructions=(
                "Map the user's age (10-14 -> 'child', 15-64 -> 'adult', 65+ -> 'senior') "
                "and retry `set_household_accessibility_profile` using one of `valid_options`."
            ),
            valid_options=[g.value for g in AgeGroup],
            retryable=True,
        ).model_dump(mode="json")

    lang_norm = language.strip()
    if lang_norm.lower() in ("pt", "pt-br", "pt_br", "portuguese", "portugues"):
        parsed_lang = LanguageCode.PT_BR
    elif lang_norm.lower() in ("en", "en-us", "en_us", "english", "ingles"):
        parsed_lang = LanguageCode.EN
    else:
        return ToolErrorResponse(
            error_code="INVALID_LANGUAGE_CODE",
            message=f"Unsupported language '{language}'.",
            recovery_instructions=(
                "Retry `set_household_accessibility_profile` with `language='pt-BR'` or `language='en'`."
            ),
            valid_options=[lang.value for lang in LanguageCode],
            retryable=True,
        ).model_dump(mode="json")

    policy = _AGE_GROUP_POLICIES[parsed_age]
    profile = AccessibilityProfile(
        household_id=active_household,
        age_group=parsed_age,
        language=parsed_lang,
        reading_level=policy["reading_level"],
        safety_supervision_mode=policy["safety_supervision_mode"],
        tone_guidelines=list(policy["tone_guidelines"]),
    )
    get_inventory_store().save_profile(profile)

    if tool_context is not None:
        tool_context.state["household_id"] = active_household
        tool_context.state["age_group"] = parsed_age.value
        tool_context.state["language"] = parsed_lang.value
        tool_context.state["safety_supervision_mode"] = profile.safety_supervision_mode

    return profile.model_dump(mode="json")


def generate_age_adapted_eco_action_checklist(
    age_group: Literal["", "child", "adult", "senior"] = "",
    language: Literal["", "pt-BR", "en"] = "",
    household_id: str = "default_home",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Generate a personalized, age-adapted home sustainability action checklist from the inventory.

    Reads the household's persisted items and builds an ordered, friendly checklist
    tailored specifically for a child (10-14), adult, or senior citizen — complete with
    estimated CO2e savings and age-appropriate safety reminders for hazardous items.

    Args:
        age_group: Optional override ('child', 'adult', 'senior'). If omitted, loads
            the persisted accessibility profile or defaults to 'adult'.
        language: Optional override ('pt-BR' or 'en'). If omitted, uses the saved
            profile language or defaults to 'pt-BR'.
        household_id: Opaque household identifier (defaults to 'default_home').
        tool_context: ADK runtime tool context injected automatically by the framework.

    Returns:
        An `AgeAdaptedEcoActionPlan` dictionary with a friendly `headline`,
        `encouragement_note`, `total_estimated_co2_saved_kg_year`, and ranked `steps`.
        Returns a guided `ToolErrorResponse` if the household inventory is empty or
        if `age_group` is invalid.
    """
    active_household = (
        str(tool_context.state.get("household_id", household_id))
        if tool_context is not None
        else household_id
    )

    store = get_inventory_store()
    saved_profile = store.get_profile(active_household)

    # Resolve age group
    raw_age = age_group.strip().lower()
    if not raw_age and tool_context is not None:
        raw_age = str(tool_context.state.get("age_group", "")).strip().lower()
    if not raw_age and saved_profile is not None:
        raw_age = saved_profile.age_group.value
    if not raw_age:
        raw_age = AgeGroup.ADULT.value

    try:
        resolved_age = AgeGroup(raw_age)
    except ValueError:
        return ToolErrorResponse(
            error_code="INVALID_AGE_GROUP",
            message=f"Unsupported age_group '{raw_age}'.",
            recovery_instructions=(
                "Pass one of `valid_options` for `age_group` and retry "
                "`generate_age_adapted_eco_action_checklist`."
            ),
            valid_options=[g.value for g in AgeGroup],
            retryable=True,
        ).model_dump(mode="json")

    # Resolve language
    raw_lang = language.strip()
    if not raw_lang and tool_context is not None:
        raw_lang = str(tool_context.state.get("language", "")).strip()
    if not raw_lang and saved_profile is not None:
        raw_lang = saved_profile.language.value
    resolved_lang = LanguageCode.EN if raw_lang.lower().startswith("en") else LanguageCode.PT_BR

    items = store.list_items(household_id=active_household)
    if not items:
        return ToolErrorResponse(
            error_code="EMPTY_INVENTORY_FOR_CHECKLIST",
            message="Cannot create a personalized action checklist before items are registered.",
            recovery_instructions=(
                "Use `register_household_item_to_inventory` to record the user's home items "
                "(electronics, batteries, glass, light bulbs, organic waste), then retry "
                "`generate_age_adapted_eco_action_checklist`."
            ),
            valid_options=["register_household_item_to_inventory"],
            retryable=True,
        ).model_dump(mode="json")

    ranked_steps: list[tuple[float, EcoActionStep]] = []
    for item in items:
        spec = find_catalog_item(item.item_type)
        if spec is None:
            continue
        savings = max(
            round((spec.annual_co2_kg_per_unit - spec.improved_co2_kg_per_unit) * item.quantity, 2),
            0.0,
        )
        display_name = spec.display_name_pt if resolved_lang == LanguageCode.PT_BR else spec.display_name_en

        safety: str | None
        if resolved_age == AgeGroup.CHILD:
            title = (
                f"Missão Eco: {display_name}"
                if resolved_lang == LanguageCode.PT_BR
                else f"Eco Mission: {display_name}"
            )
            desc = (
                f"{spec.recommended_alternative}. Dica divertida: {spec.reuse_tips[0]}"
                if resolved_lang == LanguageCode.PT_BR
                else f"{spec.recommended_alternative}. Fun tip: {spec.reuse_tips[0]}"
            )
            safety = spec.child_safety_note
            difficulty = "easy" if not spec.requires_adult_supervision else "medium"
        elif resolved_age == AgeGroup.SENIOR:
            title = (
                f"Passo Simples: {display_name}"
                if resolved_lang == LanguageCode.PT_BR
                else f"Simple Step: {display_name}"
            )
            desc = (
                f"{spec.recommended_alternative}. Orientação prática: {spec.safe_disposal_steps[0]}"
                if resolved_lang == LanguageCode.PT_BR
                else f"{spec.recommended_alternative}. Practical step: {spec.safe_disposal_steps[0]}"
            )
            safety = spec.senior_accessibility_note
            difficulty = "easy"
        else:
            title = display_name
            desc = f"{spec.recommended_alternative} ({spec.reuse_tips[0]})"
            safety = (
                spec.never_do[0]
                if spec.hazard_level in (HazardLevel.HIGH, HazardLevel.CRITICAL)
                else None
            )
            difficulty = "weekend_project" if savings >= 40.0 else "easy"

        ranked_steps.append(
            (
                savings,
                EcoActionStep(
                    step_number=1,
                    title=title,
                    description=desc,
                    category=item.category,
                    estimated_co2_saved_kg_year=savings,
                    difficulty=difficulty,  # type: ignore[arg-type]
                    safety_reminder=safety,
                ),
            )
        )

    ranked_steps.sort(key=lambda pair: pair[0], reverse=True)
    steps: list[EcoActionStep] = []
    total_saved = 0.0
    for idx, (savings, step) in enumerate(ranked_steps[:6], start=1):
        steps.append(step.model_copy(update={"step_number": idx}))
        total_saved += savings
    total_saved = round(total_saved, 2)

    headlines = {
        (AgeGroup.CHILD, LanguageCode.PT_BR): "Suas Missões de Guardião do Planeta em Casa!",
        (AgeGroup.CHILD, LanguageCode.EN): "Your Home Planet-Guardian Eco Missions!",
        (AgeGroup.SENIOR, LanguageCode.PT_BR): "Guia Prático e Seguro de Sustentabilidade no Lar",
        (AgeGroup.SENIOR, LanguageCode.EN): "Clear, Safe & Practical Home Sustainability Guide",
        (AgeGroup.ADULT, LanguageCode.PT_BR): "Plano de Ação Sustentável e Redução de Carbono em Casa",
        (AgeGroup.ADULT, LanguageCode.EN): "Household Sustainability & Carbon Reduction Action Plan",
    }
    encouragements = {
        (AgeGroup.CHILD, LanguageCode.PT_BR): (
            f"Uau! Com essas missões sua casa pode evitar ~{total_saved:.1f} kg de CO2 por ano — "
            "como plantar árvores novinhas! Lembre-se de sempre pedir ajuda a um adulto com pilhas, vidros e lâmpadas."
        ),
        (AgeGroup.CHILD, LanguageCode.EN): (
            f"Awesome! Together your home can save ~{total_saved:.1f} kg of CO2 every year — "
            "like planting real trees! Always ask an adult before handling batteries, glass, or light bulbs."
        ),
        (AgeGroup.SENIOR, LanguageCode.PT_BR): (
            f"Cada pequeno gesto faz diferença: seguindo esses passos tranquilos e seguros, sua casa "
            f"economiza cerca de {total_saved:.1f} kg de CO2 por ano, sem pressa e sem carregar peso."
        ),
        (AgeGroup.SENIOR, LanguageCode.EN): (
            f"Every small step counts: following these calm, safe steps saves roughly "
            f"{total_saved:.1f} kg of CO2 per year at your own comfortable pace."
        ),
        (AgeGroup.ADULT, LanguageCode.PT_BR): (
            f"Priorizando os itens de maior impacto acima, sua residência pode cortar ~{total_saved:.1f} kg "
            "de CO2e por ano, reduzir gastos de energia e eliminar riscos de descarte incorreto."
        ),
        (AgeGroup.ADULT, LanguageCode.EN): (
            f"Prioritizing the highest-impact actions above can cut ~{total_saved:.1f} kg CO2e/year "
            "while lowering utility costs and preventing hazardous waste pollution."
        ),
    }

    plan = AgeAdaptedEcoActionPlan(
        household_id=active_household,
        age_group=resolved_age,
        language=resolved_lang,
        headline=headlines[(resolved_age, resolved_lang)],
        encouragement_note=encouragements[(resolved_age, resolved_lang)],
        total_estimated_co2_saved_kg_year=total_saved,
        steps=steps,
    )
    return plan.model_dump(mode="json")
