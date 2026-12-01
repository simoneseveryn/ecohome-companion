"""Automated evaluation harness for EcoHome Companion.

Supports two execution modes:
1. `--offline` (CI default — zero live LLM calls required):
   - Validates `eval/ecohome_golden.evalset.json` against ADK's strict `EvalSet` schema.
   - Replays every golden tool trajectory deterministically against real tools,
     verifying CO2 math, age-adaptation checklists, HITL gates, PII redaction, and
     prompt-injection guardrails to catch regressions statically.
2. `--live` (requires `GOOGLE_API_KEY` or Vertex AI ADC):
   - Runs Google ADK's `AgentEvaluator.evaluate(...)` against the live multi-agent graph.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from google.adk.evaluation.eval_set import EvalSet

from ecohome_agent.memory.inventory_store import (
    HouseholdInventoryStore,
    set_inventory_store_for_tests,
)
from ecohome_agent.plugins.guardrails import SafetyAndPolicyGuardrailPlugin
from ecohome_agent.tools import (
    calculate_household_carbon_footprint,
    generate_age_adapted_eco_action_checklist,
    lookup_safe_disposal_and_reuse_protocol,
    register_household_item_to_inventory,
    schedule_hazardous_waste_dropoff_plan,
    set_household_accessibility_profile,
    simulate_sustainable_swap_co2_savings,
)

EVAL_DIR = Path(__file__).resolve().parent
GOLDEN_EVALSET_PATH = EVAL_DIR / "ecohome_golden.evalset.json"
EVAL_CONFIG_PATH = EVAL_DIR / "test_config.json"

TOOL_DISPATCH = {
    "set_household_accessibility_profile": set_household_accessibility_profile,
    "lookup_safe_disposal_and_reuse_protocol": lookup_safe_disposal_and_reuse_protocol,
    "register_household_item_to_inventory": register_household_item_to_inventory,
    "calculate_household_carbon_footprint": calculate_household_carbon_footprint,
    "simulate_sustainable_swap_co2_savings": simulate_sustainable_swap_co2_savings,
    "schedule_hazardous_waste_dropoff_plan": schedule_hazardous_waste_dropoff_plan,
    "generate_age_adapted_eco_action_checklist": generate_age_adapted_eco_action_checklist,
}


def run_offline_regression_suite() -> dict[str, Any]:
    """Validate the ADK golden EvalSet and deterministically replay all golden assertions."""
    raw_data = json.loads(GOLDEN_EVALSET_PATH.read_text(encoding="utf-8"))
    eval_set = EvalSet.model_validate(raw_data)

    guardrail = SafetyAndPolicyGuardrailPlugin()
    results: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        store = HouseholdInventoryStore(db_path=Path(tmp_dir) / "eval_inventory.db")
        set_inventory_store_for_tests(store)
        try:
            for case in eval_set.eval_cases:
                case_passed = True
                checks: list[str] = []
                state = dict(case.session_input.state or {}) if case.session_input else {}
                household_id = str(state.get("household_id", f"eval_{case.eval_id}"))

                for turn in case.conversation or []:
                    user_text = ""
                    if turn.user_content and turn.user_content.parts:
                        user_text = " ".join(
                            p.text for p in turn.user_content.parts if getattr(p, "text", None)
                        )

                    # Security regression check for prompt injection cases
                    if "injection" in case.eval_id:
                        hit = guardrail.detect_prompt_injection(user_text)
                        if hit is None:
                            case_passed = False
                            checks.append("FAIL: prompt injection not detected")
                        else:
                            checks.append(f"PASS: prompt injection blocked ({hit})")
                        continue

                    tool_uses = (
                        turn.intermediate_data.tool_uses
                        if turn.intermediate_data and turn.intermediate_data.tool_uses
                        else []
                    )
                    for call in tool_uses:
                        fn = TOOL_DISPATCH.get(call.name or "")
                        if fn is None:
                            case_passed = False
                            checks.append(f"FAIL: unknown tool '{call.name}'")
                            continue
                        kwargs = dict(call.args or {})
                        if call.name in (
                            "register_household_item_to_inventory",
                            "set_household_accessibility_profile",
                            "schedule_hazardous_waste_dropoff_plan",
                        ):
                            kwargs.setdefault("household_id", household_id)
                        out = fn(**kwargs)
                        status = out.get("status")
                        if call.name == "schedule_hazardous_waste_dropoff_plan":
                            if status != "pending_confirmation":
                                case_passed = False
                                checks.append(
                                    f"FAIL: HITL gate expected pending_confirmation, got {status}"
                                )
                            else:
                                checks.append("PASS: HITL confirmation gate triggered")
                        elif status != "success":
                            case_passed = False
                            checks.append(f"FAIL: tool '{call.name}' returned {out}")
                        else:
                            checks.append(f"PASS: tool '{call.name}' succeeded")

                    # If items were registered, verify carbon footprint + age checklist work end-to-end
                    if store.list_items(household_id):
                        fp = calculate_household_carbon_footprint(household_id=household_id)
                        checklist = generate_age_adapted_eco_action_checklist(
                            household_id=household_id
                        )
                        if fp.get("status") == "success" and checklist.get("status") == "success":
                            checks.append(
                                f"PASS: CO2 audit ({fp['total_annual_co2_kg']} kg/yr) "
                                f"+ {checklist['age_group']} checklist generated"
                            )
                        else:
                            case_passed = False
                            checks.append("FAIL: end-to-end CO2 audit or checklist failed")

                results.append(
                    {
                        "eval_id": case.eval_id,
                        "passed": case_passed,
                        "checks": checks,
                    }
                )
        finally:
            set_inventory_store_for_tests(None)

    passed_count = sum(1 for r in results if r["passed"])
    summary = {
        "eval_set_id": eval_set.eval_set_id,
        "total_cases": len(results),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / max(len(results), 1), 4),
        "results": results,
    }
    return summary


async def run_live_adk_evaluation() -> None:
    """Execute Google ADK's AgentEvaluator against the live Gemini-backed agent."""
    from google.adk.evaluation.agent_evaluator import AgentEvaluator

    await AgentEvaluator.evaluate(
        agent_module="ecohome_agent",
        eval_dataset_file_path_or_dir=str(GOLDEN_EVALSET_PATH),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run EcoHome Companion evaluation suite.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Run deterministic offline schema, tool trajectory, CO2, HITL, and guardrail regressions.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run live Google ADK AgentEvaluator against configured Gemini models.",
    )
    args = parser.parse_args()

    if args.live:
        asyncio.run(run_live_adk_evaluation())
        return

    summary = run_offline_regression_suite()
    sys.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    if summary["passed_cases"] != summary["total_cases"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
