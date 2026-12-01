"""Tests verifying Category 4: Structured JSON Logging, Intent vs Outcome, & OpenTelemetry."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from ecohome_agent.observability.logging import configure_structured_logging
from ecohome_agent.observability.tracing import configure_tracing
from ecohome_agent.plugins.observability_plugin import ObservabilityPlugin


@pytest.mark.asyncio
async def test_observability_plugin_captures_intent_vs_outcome_json_and_otel_spans() -> None:
    """Verify paired Intent/Outcome structured JSON logs, PII scrubbing, and OTel spans."""
    log_buffer = io.StringIO()
    span_exporter = InMemorySpanExporter()

    configure_tracing(
        service_name="ecohome-test",
        custom_exporter=span_exporter,
        force_reconfigure=True,
    )
    configure_structured_logging(
        level="INFO",
        json_output=True,
        stream=log_buffer,
    )

    plugin = ObservabilityPlugin()
    tool = SimpleNamespace(name="register_household_item_to_inventory")
    tool_ctx = SimpleNamespace(
        agent_name="inventory_manager_agent",
        invocation_id="inv_obs_01",
        function_call_id="fc_01",
    )

    # 1. Capture Intent before tool call (including PII to verify log scrubber)
    await plugin.before_tool_callback(
        tool=tool,  # type: ignore[arg-type]
        tool_args={"category": "batteries", "notes": "owner john.doe@example.com"},
        tool_context=tool_ctx,  # type: ignore[arg-type]
    )
    # 2. Capture Outcome after tool call
    await plugin.after_tool_callback(
        tool=tool,  # type: ignore[arg-type]
        tool_args={"category": "batteries"},
        tool_context=tool_ctx,  # type: ignore[arg-type]
        result={"status": "success"},
    )

    lines = [line for line in log_buffer.getvalue().strip().splitlines() if line.strip()]
    assert len(lines) >= 2

    records = [json.loads(line) for line in lines]
    intent_rec = next(r for r in records if r["event"] == "tool_execution_intent")
    outcome_rec = next(r for r in records if r["event"] == "tool_execution_outcome")

    assert intent_rec["severity"] == "INFO"
    assert intent_rec["intended_action"] == "call_tool:register_household_item_to_inventory"
    assert "john.doe@example.com" not in json.dumps(intent_rec)
    assert "[REDACTED_EMAIL]" in json.dumps(intent_rec)

    assert outcome_rec["actual_status"] == "success"
    assert outcome_rec["intent_matched_outcome"] is True
    assert outcome_rec["duration_ms"] >= 0.0

    # Verify OpenTelemetry spans recorded
    spans = span_exporter.get_finished_spans()
    tool_spans = [s for s in spans if s.name == "tool.register_household_item_to_inventory"]
    assert len(tool_spans) == 1
    assert tool_spans[0].attributes["gen_ai.tool.name"] == "register_household_item_to_inventory"
    assert tool_spans[0].attributes["ecohome.intent_matched_outcome"] is True
