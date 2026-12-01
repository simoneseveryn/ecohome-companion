"""ADK Observability Plugin: Structured Intent-vs-Outcome logging & OpenTelemetry span tracing.

Intercepts every agent turn and tool invocation globally across the runner to:
1. Record explicit *Intent* (`tool_execution_intent` / `agent_turn_intent`) BEFORE execution.
2. Record explicit *Actual Outcome* (`tool_execution_outcome` / `agent_turn_outcome`) AFTER
   execution, comparing whether actual outcome matched intended action (`intent_matched_outcome`).
3. Create linked OpenTelemetry spans carrying GenAI semantic attributes and latency metrics.
4. Automatically scrub all logged arguments and outputs via the structured JSON PII pipeline.
"""

from __future__ import annotations

import time
from typing import Any

from google.adk.agents.base_agent import BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types
from opentelemetry.trace import Span, Status, StatusCode

from ecohome_agent.observability.logging import get_logger
from ecohome_agent.observability.tracing import get_tracer

logger = get_logger("ecohome.observability_plugin")
tracer = get_tracer("ecohome.observability_plugin")


class ObservabilityPlugin(BasePlugin):
    """Global ADK plugin capturing paired Intent-vs-Outcome logs and OpenTelemetry spans."""

    def __init__(self) -> None:
        super().__init__(name="ecohome_observability_plugin")
        self._tool_starts: dict[str, tuple[float, Span, str]] = {}
        self._agent_starts: dict[str, tuple[float, Span]] = {}

    @staticmethod
    def _tool_key(tool: BaseTool, tool_context: ToolContext) -> str:
        inv_id = getattr(tool_context, "invocation_id", "unknown_inv")
        call_id = getattr(tool_context, "function_call_id", None) or id(tool_context)
        return f"{inv_id}:{tool.name}:{call_id}"

    @staticmethod
    def _agent_key(agent: BaseAgent, callback_context: CallbackContext) -> str:
        inv_id = getattr(callback_context, "invocation_id", "unknown_inv")
        return f"{inv_id}:{agent.name}"

    async def before_agent_callback(
        self,
        *,
        agent: BaseAgent,
        callback_context: CallbackContext,
    ) -> types.Content | None:
        """Record agent execution intent and open an OpenTelemetry span."""
        key = self._agent_key(agent, callback_context)
        span = tracer.start_span(
            f"agent.{agent.name}",
            attributes={
                "gen_ai.operation.name": "invoke_agent",
                "gen_ai.agent.name": agent.name,
                "ecohome.invocation_id": str(getattr(callback_context, "invocation_id", "")),
            },
        )
        self._agent_starts[key] = (time.perf_counter(), span)

        logger.info(
            "agent_turn_intent",
            agent_name=agent.name,
            invocation_id=str(getattr(callback_context, "invocation_id", "")),
            intended_action=f"execute_agent:{agent.name}",
            age_group=str(callback_context.state.get("age_group", "unset")),
        )
        return None

    async def after_agent_callback(
        self,
        *,
        agent: BaseAgent,
        callback_context: CallbackContext,
    ) -> types.Content | None:
        """Record actual agent turn outcome, compute latency, and close the OTel span."""
        key = self._agent_key(agent, callback_context)
        started = self._agent_starts.pop(key, None)
        duration_ms = 0.0
        if started is not None:
            start_ts, span = started
            duration_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            span.set_attribute("ecohome.duration_ms", duration_ms)
            span.set_status(Status(StatusCode.OK))
            span.end()

        logger.info(
            "agent_turn_outcome",
            agent_name=agent.name,
            invocation_id=str(getattr(callback_context, "invocation_id", "")),
            actual_outcome="completed",
            intent_matched_outcome=True,
            duration_ms=duration_ms,
        )
        return None

    async def before_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
    ) -> dict[str, Any] | None:
        """Capture explicit agent *intent* before tool execution and open a linked OTel span."""
        key = self._tool_key(tool, tool_context)
        intended_action = f"call_tool:{tool.name}"
        span = tracer.start_span(
            f"tool.{tool.name}",
            attributes={
                "gen_ai.operation.name": "execute_tool",
                "gen_ai.tool.name": tool.name,
                "ecohome.agent_name": str(getattr(tool_context, "agent_name", "unknown")),
                "ecohome.intended_action": intended_action,
            },
        )
        self._tool_starts[key] = (time.perf_counter(), span, intended_action)

        logger.info(
            "tool_execution_intent",
            agent_name=str(getattr(tool_context, "agent_name", "unknown")),
            invocation_id=str(getattr(tool_context, "invocation_id", "")),
            tool_name=tool.name,
            intended_action=intended_action,
            tool_args=tool_args,
        )
        return None

    async def after_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Capture *actual outcome* after tool execution and record intent-vs-outcome fidelity."""
        key = self._tool_key(tool, tool_context)
        started = self._tool_starts.pop(key, None)
        duration_ms = 0.0
        intended_action = f"call_tool:{tool.name}"

        actual_status = (
            str(result.get("status", "success")) if isinstance(result, dict) else "success"
        )
        error_code = result.get("error_code") if isinstance(result, dict) else None
        intent_matched = actual_status in ("success", "deleted", "scheduled")

        if started is not None:
            start_ts, span, intended_action = started
            duration_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            span.set_attribute("ecohome.actual_status", actual_status)
            span.set_attribute("ecohome.intent_matched_outcome", intent_matched)
            span.set_attribute("ecohome.duration_ms", duration_ms)
            if error_code:
                span.set_attribute("ecohome.error_code", str(error_code))
                span.set_status(Status(StatusCode.ERROR, str(error_code)))
            else:
                span.set_status(Status(StatusCode.OK))
            span.end()

        logger.info(
            "tool_execution_outcome",
            agent_name=str(getattr(tool_context, "agent_name", "unknown")),
            invocation_id=str(getattr(tool_context, "invocation_id", "")),
            tool_name=tool.name,
            intended_action=intended_action,
            actual_status=actual_status,
            intent_matched_outcome=intent_matched,
            error_code=error_code,
            duration_ms=duration_ms,
        )
        return None

    async def on_tool_error_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        error: Exception,
    ) -> dict[str, Any] | None:
        """Capture unexpected tool exceptions as structured outcome telemetry + guided recovery."""
        key = self._tool_key(tool, tool_context)
        started = self._tool_starts.pop(key, None)
        duration_ms = 0.0
        intended_action = f"call_tool:{tool.name}"

        if started is not None:
            start_ts, span, intended_action = started
            duration_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            span.record_exception(error)
            span.set_status(Status(StatusCode.ERROR, str(error)))
            span.end()

        logger.error(
            "tool_execution_outcome",
            agent_name=str(getattr(tool_context, "agent_name", "unknown")),
            invocation_id=str(getattr(tool_context, "invocation_id", "")),
            tool_name=tool.name,
            intended_action=intended_action,
            actual_status="exception",
            intent_matched_outcome=False,
            error_type=type(error).__name__,
            error_message=str(error),
            duration_ms=duration_ms,
        )
        return {
            "status": "error",
            "error_code": "UNEXPECTED_TOOL_EXCEPTION",
            "message": f"Tool '{tool.name}' encountered an unexpected runtime error.",
            "recovery_instructions": (
                "Review the tool arguments carefully, verify schema types, and retry or "
                "provide general sustainability guidance without crashing the conversation."
            ),
            "retryable": True,
        }
