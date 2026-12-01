"""Tests verifying Category 3 & 5: Multi-Agent ADK Graph, Model Routing, Server, and Eval Suite."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.evaluation.eval_set import EvalSet

from ecohome_agent.agent import build_adk_app, build_agent_hierarchy
from ecohome_agent.config.model_routing import ModelRouter, ModelTier, TaskComplexity
from ecohome_agent.server import fastapi_app
from eval.run_eval import GOLDEN_EVALSET_PATH, run_offline_regression_suite


def test_multi_agent_hierarchy_and_strategic_model_routing() -> None:
    """Verify Coordinator + SequentialAgent pipeline + Flash vs Pro strategic routing."""
    coordinator, router = build_agent_hierarchy()
    assert isinstance(coordinator, LlmAgent)
    assert coordinator.name == "eco_home_coordinator"
    assert coordinator.model == router.model_for(TaskComplexity.COORDINATOR_TRIAGE)

    sub_map = {sub.name: sub for sub in coordinator.sub_agents}
    assert set(sub_map.keys()) == {
        "inventory_manager_agent",
        "sustainability_plan_pipeline",
        "quick_eco_guide_agent",
    }

    pipeline = sub_map["sustainability_plan_pipeline"]
    assert isinstance(pipeline, SequentialAgent)
    stage_names = [stage.name for stage in pipeline.sub_agents]
    assert stage_names == [
        "carbon_auditor_agent",
        "disposal_safety_specialist_agent",
        "inclusive_coach_agent",
    ]

    # Verify Pro model routed to deep carbon planning and Flash to fast stages
    carbon_stage = pipeline.sub_agents[0]
    coach_stage = pipeline.sub_agents[2]
    assert isinstance(carbon_stage, LlmAgent)
    assert isinstance(coach_stage, LlmAgent)
    assert router.resolve(TaskComplexity.CARBON_FOOTPRINT_PLANNING).tier == ModelTier.REASONING
    assert router.resolve(TaskComplexity.INCLUSIVE_COACHING).tier == ModelTier.FAST
    assert carbon_stage.model == router.model_for(TaskComplexity.CARBON_FOOTPRINT_PLANNING)
    assert coach_stage.model == router.model_for(TaskComplexity.INCLUSIVE_COACHING)
    assert carbon_stage.model != coach_stage.model


def test_adk_app_wires_compaction_resumability_and_plugins() -> None:
    """Verify ADK App exposes compaction, resumable HITL, and all 4 enterprise plugins."""
    adk_app = build_adk_app()
    assert adk_app.events_compaction_config is not None
    assert adk_app.resumability_config is not None
    assert adk_app.resumability_config.is_resumable is True

    plugin_names = [p.name for p in adk_app.plugins]
    assert "ecohome_observability_plugin" in plugin_names
    assert "ecohome_safety_guardrail_plugin" in plugin_names
    assert "reflect_retry_tool_plugin" in plugin_names
    assert "background_memory_plugin" in plugin_names

    mem_plugin = next(p for p in adk_app.plugins if p.name == "background_memory_plugin")
    assert getattr(mem_plugin, "consolidator", None) is not None


def test_golden_evalset_validates_against_adk_schema_and_passes_offline_suite() -> None:
    """Verify golden dataset conforms to ADK EvalSet schema and passes 100% of offline checks."""
    raw = json.loads(Path(GOLDEN_EVALSET_PATH).read_text(encoding="utf-8"))
    eval_set = EvalSet.model_validate(raw)
    assert len(eval_set.eval_cases) == 6

    summary = run_offline_regression_suite()
    assert summary["total_cases"] == 6
    assert summary["passed_cases"] == 6
    assert summary["pass_rate"] == 1.0


def test_fastapi_health_and_metadata_endpoints() -> None:
    """Verify Cloud Run FastAPI health probe and observability metadata endpoints."""
    with TestClient(fastapi_app) as client:
        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        meta = client.get("/metadata")
        assert meta.status_code == 200
        body = meta.json()
        assert "model_routing" in body
        assert "compaction" in body
        assert "CarbonFootprintReport" in body["tool_schemas"]
        assert ModelRouter().routing_table() == body["model_routing"]
