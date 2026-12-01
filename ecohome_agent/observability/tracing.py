"""OpenTelemetry distributed tracing setup for EcoHome Companion.

Links spans end-to-end across user request -> coordinator agent -> specialist
sub-agents -> tool executions -> background memory consolidation. Supports:
- Google Cloud Trace (`CloudTraceSpanExporter`) in GCP deployments
- Standard OTLP (`OTLPSpanExporter`) for Jaeger / OpenTelemetry Collector
- Console or InMemory exporter for local debugging and automated tests
"""

from __future__ import annotations

from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)

_TRACING_CONFIGURED = False


def configure_tracing(
    *,
    service_name: str = "ecohome-companion",
    exporter_mode: str = "none",
    project_id: str | None = None,
    otlp_endpoint: str | None = None,
    custom_exporter: SpanExporter | None = None,
    force_reconfigure: bool = False,
) -> TracerProvider:
    """Initialize and register the global OpenTelemetry TracerProvider.

    Args:
        service_name: OpenTelemetry `service.name` resource attribute.
        exporter_mode: One of `'cloud_trace'`, `'otlp'`, `'console'`, or `'none'`.
        project_id: GCP project ID required when `exporter_mode='cloud_trace'`.
        otlp_endpoint: OTLP HTTP endpoint when `exporter_mode='otlp'`.
        custom_exporter: Optional exporter override (e.g., `InMemorySpanExporter` in tests).
        force_reconfigure: Recreate and attach span processor (primarily for tests).

    Returns:
        The configured OpenTelemetry `TracerProvider`.
    """
    global _TRACING_CONFIGURED
    current_provider = trace.get_tracer_provider()

    if _TRACING_CONFIGURED and not force_reconfigure and isinstance(current_provider, TracerProvider):
        return current_provider

    resource = Resource.create(
        {
            "service.name": service_name,
            "service.version": "1.0.0",
            "deployment.framework": "google-adk",
        }
    )

    # Reuse existing SDK TracerProvider if already installed (OTel allows one global set)
    if isinstance(current_provider, TracerProvider):
        provider = current_provider
    else:
        provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(provider)

    if custom_exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(custom_exporter))
    elif exporter_mode == "cloud_trace":
        from opentelemetry.exporter.cloud_trace import (  # type: ignore[import-untyped]
            CloudTraceSpanExporter,
        )

        gcp_exporter = CloudTraceSpanExporter(project_id=project_id)
        provider.add_span_processor(BatchSpanProcessor(gcp_exporter))
    elif exporter_mode == "otlp":
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (  # type: ignore[import-untyped]
            OTLPSpanExporter,
        )

        otlp_exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
        provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
    elif exporter_mode == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    _TRACING_CONFIGURED = True
    return provider


def get_tracer(name: str = "ecohome_agent") -> trace.Tracer:
    """Return an OpenTelemetry Tracer bound to the active TracerProvider."""
    return trace.get_tracer(name, "1.0.0")


def get_current_trace_context() -> dict[str, Any]:
    """Return active OpenTelemetry trace_id and span_id hex strings for log correlation."""
    span = trace.get_current_span()
    if span is None:
        return {}
    ctx = span.get_span_context()
    if not ctx or not ctx.is_valid:
        return {}
    return {
        "trace_id": format(ctx.trace_id, "032x"),
        "span_id": format(ctx.span_id, "016x"),
        "trace_sampled": bool(ctx.trace_flags.sampled),
    }
