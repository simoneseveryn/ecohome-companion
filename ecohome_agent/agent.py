"""Multi-agent ADK orchestration and App definition for EcoHome Companion.

Implements proven ADK multi-agent patterns instead of a monolithic prompt:
- **Coordinator (`eco_home_coordinator`)**: Fast-tier LlmAgent greeting users, managing
  inclusive accessibility profiles, and routing requests to specialist sub-agents.
- **Inventory Manager (`inventory_manager_agent`)**: Fast-tier LlmAgent owning persistent
  household inventory CRUD and HITL-protected item deletion.
- **Sustainability Assessment Pipeline (`sustainability_plan_pipeline`)**: `SequentialAgent`
  chaining:
    1. `carbon_auditor_agent` (Reasoning tier: Gemini Pro) -> `output_key="carbon_audit"`
    2. `disposal_safety_specialist_agent` (Fast tier: Gemini Flash) -> `output_key="safety_protocol"`
    3. `inclusive_coach_agent` (Fast tier: Gemini Flash) -> age-adapted action plan
- **Quick Eco-Guide (`quick_eco_guide_agent`)**: Fast-tier LlmAgent for instant single-item
  disposal, reuse, and CO2 swap answers.

Exports `root_agent` and `app` for seamless discovery by `adk web`, `adk run`,
`adk eval`, `adk api_server`, and `agents-cli deploy`.
"""

from __future__ import annotations

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.apps.app import App, ResumabilityConfig
from google.adk.plugins.reflect_retry_tool_plugin import ReflectAndRetryToolPlugin
from google.adk.tools import FunctionTool

from ecohome_agent.config.model_routing import ModelRouter, TaskComplexity
from ecohome_agent.config.settings import EcoHomeSettings, get_settings
from ecohome_agent.memory.async_memory import (
    AsyncMemoryConsolidator,
    BackgroundMemoryPlugin,
    ConsolidatedMemoryJournal,
)
from ecohome_agent.memory.compaction import (
    build_adk_compaction_config,
    build_adk_context_cache_config,
)
from ecohome_agent.plugins.guardrails import SafetyAndPolicyGuardrailPlugin
from ecohome_agent.plugins.observability_plugin import ObservabilityPlugin
from ecohome_agent.prompts.constitution import (
    CARBON_AUDITOR_INSTRUCTION,
    COORDINATOR_CONSTITUTION,
    DISPOSAL_SAFETY_SPECIALIST_INSTRUCTION,
    INCLUSIVE_COACH_INSTRUCTION,
    INVENTORY_MANAGER_INSTRUCTION,
    QUICK_ECO_GUIDE_INSTRUCTION,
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


def build_agent_hierarchy(
    settings: EcoHomeSettings | None = None,
) -> tuple[LlmAgent, ModelRouter]:
    """Construct the multi-agent hierarchy with strategic Flash/Pro model routing."""
    cfg = settings or get_settings()
    router = ModelRouter(cfg)

    # HITL-protected FunctionTools requiring explicit human confirmation
    remove_item_hitl_tool = FunctionTool(
        remove_household_item_from_inventory,
        require_confirmation=True,
    )
    schedule_hazardous_hitl_tool = FunctionTool(
        schedule_hazardous_waste_dropoff_plan,
        require_confirmation=True,
    )

    # Specialist 1: Persistent Inventory Manager (Fast Tier)
    inventory_manager_agent = LlmAgent(
        name="inventory_manager_agent",
        model=router.model_for(TaskComplexity.INVENTORY_CRUD),
        description=(
            "Manages the household's persistent sustainability inventory across electronics, "
            "batteries, glass, light bulbs, and organic waste (add, list, update, and "
            "HITL-confirmed deletion)."
        ),
        instruction=INVENTORY_MANAGER_INSTRUCTION,
        tools=[
            register_household_item_to_inventory,
            list_household_inventory_items,
            remove_item_hitl_tool,
        ],
    )

    # Specialist 2 (Sequential Pipeline): Carbon Auditor (Pro) -> Safety (Flash) -> Coach (Flash)
    carbon_auditor_agent = LlmAgent(
        name="carbon_auditor_agent",
        model=router.model_for(TaskComplexity.CARBON_FOOTPRINT_PLANNING),
        description=(
            "Calculates annual household CO2e emissions, simulates high-impact sustainable "
            "swaps, and ranks priority carbon reductions using the Reasoning model tier."
        ),
        instruction=CARBON_AUDITOR_INSTRUCTION,
        tools=[
            calculate_household_carbon_footprint,
            simulate_sustainable_swap_co2_savings,
        ],
        output_key="carbon_audit",
    )

    disposal_safety_specialist_agent = LlmAgent(
        name="disposal_safety_specialist_agent",
        model=router.model_for(TaskComplexity.SAFETY_PROTOCOL_CHECK),
        description=(
            "Evaluates physical hazards (mercury CFL bulbs, lithium/button batteries, broken "
            "glass, e-waste, cooking oil), looks up safe disposal/reuse rules, and enforces "
            "HITL adult confirmation for hazardous drop-off plans."
        ),
        instruction=DISPOSAL_SAFETY_SPECIALIST_INSTRUCTION,
        tools=[
            list_household_inventory_items,
            lookup_safe_disposal_and_reuse_protocol,
            schedule_hazardous_hitl_tool,
        ],
        output_key="safety_protocol",
    )

    inclusive_coach_agent = LlmAgent(
        name="inclusive_coach_agent",
        model=router.model_for(TaskComplexity.INCLUSIVE_COACHING),
        description=(
            "Synthesizes carbon audits and safety protocols into an encouraging, bilingual "
            "action checklist adapted for children (10+), adults, or seniors (65+)."
        ),
        instruction=INCLUSIVE_COACH_INSTRUCTION,
        tools=[generate_age_adapted_eco_action_checklist],
    )

    sustainability_plan_pipeline = SequentialAgent(
        name="sustainability_plan_pipeline",
        description=(
            "End-to-end 3-stage household sustainability workflow: (1) Deep CO2e carbon audit "
            "(Pro), (2) Hazardous safety & circular reuse check (Flash), and (3) Age-adapted "
            "coaching checklist for ages 10 to senior (Flash)."
        ),
        sub_agents=[
            carbon_auditor_agent,
            disposal_safety_specialist_agent,
            inclusive_coach_agent,
        ],
    )

    # Specialist 3: Quick Single-Item Eco Guide (Fast Tier)
    quick_eco_guide_agent = LlmAgent(
        name="quick_eco_guide_agent",
        model=router.model_for(TaskComplexity.QUICK_DISPOSAL_LOOKUP),
        description=(
            "Handles rapid single-item questions about safe disposal, reuse tips, or "
            "individual CO2 swap comparisons with minimal latency."
        ),
        instruction=QUICK_ECO_GUIDE_INSTRUCTION,
        tools=[
            lookup_safe_disposal_and_reuse_protocol,
            simulate_sustainable_swap_co2_savings,
        ],
    )

    # Root Coordinator (Fast Tier)
    coordinator = LlmAgent(
        name="eco_home_coordinator",
        model=router.model_for(TaskComplexity.COORDINATOR_TRIAGE),
        description=(
            "Inclusive home sustainability companion (ages 10 to senior) coordinating inventory "
            "tracking, CO2 reduction audits, safe hazardous disposal, and eco-habit coaching."
        ),
        instruction=COORDINATOR_CONSTITUTION,
        tools=[set_household_accessibility_profile],
        sub_agents=[
            inventory_manager_agent,
            sustainability_plan_pipeline,
            quick_eco_guide_agent,
        ],
    )

    return coordinator, router


def build_adk_app(
    *,
    settings: EcoHomeSettings | None = None,
    memory_consolidator: AsyncMemoryConsolidator | None = None,
) -> App:
    """Create the full ADK App with compaction, resumable HITL, guardrails, and observability."""
    cfg = settings or get_settings()
    coordinator, _ = build_agent_hierarchy(cfg)

    active_consolidator = memory_consolidator or AsyncMemoryConsolidator(
        journal=ConsolidatedMemoryJournal(db_path=cfg.inventory_db_path),
    )

    plugins = [
        ObservabilityPlugin(),
        SafetyAndPolicyGuardrailPlugin(
            enable_model_armor=cfg.enable_model_armor,
            model_armor_template_id=cfg.model_armor_template_id,
        ),
        ReflectAndRetryToolPlugin(
            max_retries=2,
            throw_exception_if_retry_exceeded=False,
        ),
        BackgroundMemoryPlugin(
            consolidator=active_consolidator,
            root_agent_name=coordinator.name,
        ),
    ]

    return App(
        name="ecohome_agent",
        root_agent=coordinator,
        plugins=plugins,
        events_compaction_config=build_adk_compaction_config(cfg),
        context_cache_config=build_adk_context_cache_config(cfg),
        resumability_config=ResumabilityConfig(is_resumable=True),
    )


# Canonical ADK module-level exports discovered by `adk web`, `adk run`, `adk eval`, `agents-cli`
app: App = build_adk_app()
root_agent: LlmAgent = app.root_agent  # type: ignore[assignment]
