"""Strategic Model Routing across fast low-latency tasks and complex reasoning plans.

Routes lightweight operations (coordinator triage, inventory CRUD, quick disposal
lookups, age-tone adaptation, safety checks) to Gemini Flash for speed and cost
efficiency, while reserving Gemini Pro for multi-item carbon footprint modeling,
trade-off optimization, and deep household sustainability roadmaps.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ecohome_agent.config.settings import EcoHomeSettings, get_settings


class ModelTier(StrEnum):
    """Logical model cost/latency tiers."""

    FAST = "fast"
    REASONING = "reasoning"


class TaskComplexity(StrEnum):
    """Agent task profiles mapped to model tiers."""

    COORDINATOR_TRIAGE = "coordinator_triage"
    INVENTORY_CRUD = "inventory_crud"
    QUICK_DISPOSAL_LOOKUP = "quick_disposal_lookup"
    SAFETY_PROTOCOL_CHECK = "safety_protocol_check"
    INCLUSIVE_COACHING = "inclusive_coaching"
    CARBON_FOOTPRINT_PLANNING = "carbon_footprint_planning"
    SELF_EVALUATION_JUDGE = "self_evaluation_judge"


TASK_TIER_MAP: dict[TaskComplexity, ModelTier] = {
    TaskComplexity.COORDINATOR_TRIAGE: ModelTier.FAST,
    TaskComplexity.INVENTORY_CRUD: ModelTier.FAST,
    TaskComplexity.QUICK_DISPOSAL_LOOKUP: ModelTier.FAST,
    TaskComplexity.SAFETY_PROTOCOL_CHECK: ModelTier.FAST,
    TaskComplexity.INCLUSIVE_COACHING: ModelTier.FAST,
    TaskComplexity.CARBON_FOOTPRINT_PLANNING: ModelTier.REASONING,
    TaskComplexity.SELF_EVALUATION_JUDGE: ModelTier.REASONING,
}


@dataclass(frozen=True)
class ModelRouteDecision:
    """Audit-friendly model selection decision returned by ModelRouter."""

    task: TaskComplexity
    tier: ModelTier
    model_name: str
    rationale: str


class ModelRouter:
    """Deterministic strategic router mapping agent roles to appropriate Gemini models."""

    def __init__(self, settings: EcoHomeSettings | None = None) -> None:
        self._settings = settings or get_settings()

    def resolve(self, task: TaskComplexity) -> ModelRouteDecision:
        """Select the optimal model for a given task complexity profile."""
        tier = TASK_TIER_MAP[task]
        if tier == ModelTier.REASONING:
            return ModelRouteDecision(
                task=task,
                tier=tier,
                model_name=self._settings.reasoning_model,
                rationale=(
                    f"Task '{task.value}' requires multi-variable carbon modeling, "
                    "prioritization, or rigorous rubric evaluation -> routed to Reasoning tier."
                ),
            )
        return ModelRouteDecision(
            task=task,
            tier=tier,
            model_name=self._settings.fast_model,
            rationale=(
                f"Task '{task.value}' prioritizes low latency and high tool-calling "
                "responsiveness -> routed to Fast tier."
            ),
        )

    def model_for(self, task: TaskComplexity) -> str:
        """Convenience helper returning only the resolved Gemini model name."""
        return self.resolve(task).model_name

    def routing_table(self) -> dict[str, dict[str, str]]:
        """Export the full routing policy table for observability and documentation."""
        return {
            task.value: {
                "tier": self.resolve(task).tier.value,
                "model": self.resolve(task).model_name,
            }
            for task in TaskComplexity
        }
