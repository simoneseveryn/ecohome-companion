"""Observability stack: OpenTelemetry distributed tracing and PII-safe structured JSON logs."""

from ecohome_agent.observability.logging import configure_structured_logging, get_logger
from ecohome_agent.observability.tracing import (
    configure_tracing,
    get_current_trace_context,
    get_tracer,
)

__all__ = [
    "configure_structured_logging",
    "configure_tracing",
    "get_current_trace_context",
    "get_logger",
    "get_tracer",
]
