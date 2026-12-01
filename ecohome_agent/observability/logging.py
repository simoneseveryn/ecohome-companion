"""Structured JSON logging powered by structlog with automatic PII redaction and trace correlation.

Every log line is emitted as structured JSON containing Google Cloud Logging
compatible `severity`, ISO-8601 `timestamp`, OpenTelemetry `trace_id`/`span_id`,
and active PII scrubbing before serialization.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import MutableMapping
from typing import Any, TextIO, cast

import structlog

from ecohome_agent.observability.tracing import get_current_trace_context
from ecohome_agent.security.pii_redactor import PiiRedactor, get_pii_redactor


def _add_cloud_logging_severity(
    _logger: Any,
    method_name: str,
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    """Map structlog log level names to Google Cloud Logging severity levels."""
    severity_map = {
        "debug": "DEBUG",
        "info": "INFO",
        "warning": "WARNING",
        "warn": "WARNING",
        "error": "ERROR",
        "critical": "CRITICAL",
        "exception": "ERROR",
    }
    event_dict["severity"] = severity_map.get(method_name.lower(), "INFO")
    return event_dict


def _inject_otel_trace_context(
    _logger: Any,
    _method_name: str,
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    """Correlate structured JSON logs with active OpenTelemetry trace & span IDs."""
    trace_ctx = get_current_trace_context()
    if trace_ctx:
        event_dict.setdefault("trace_id", trace_ctx["trace_id"])
        event_dict.setdefault("span_id", trace_ctx["span_id"])
    return event_dict


def build_pii_scrubbing_processor(
    redactor: PiiRedactor | None = None,
) -> structlog.typing.Processor:
    """Create a structlog processor that actively redacts PII from every log event."""
    active_redactor = redactor or get_pii_redactor()

    def _scrub_pii(
        _logger: Any,
        _method_name: str,
        event_dict: MutableMapping[str, Any],
    ) -> MutableMapping[str, Any]:
        return cast(MutableMapping[str, Any], active_redactor.scrub_structure(dict(event_dict)))

    return _scrub_pii


def configure_structured_logging(
    *,
    level: str = "INFO",
    json_output: bool = True,
    stream: TextIO | None = None,
    redactor: PiiRedactor | None = None,
) -> None:
    """Configure structlog and stdlib logging to emit PII-scrubbed structured JSON logs."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    target_stream = stream or sys.stdout

    logging.basicConfig(
        format="%(message)s",
        stream=target_stream,
        level=numeric_level,
        force=True,
    )

    processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _add_cloud_logging_severity,
        _inject_otel_trace_context,
        build_pii_scrubbing_processor(redactor),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if json_output:
        processors.append(structlog.processors.JSONRenderer(sort_keys=True))
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        logger_factory=structlog.PrintLoggerFactory(file=target_stream),
        cache_logger_on_first_use=False,
    )


def get_logger(name: str = "ecohome_agent") -> structlog.typing.FilteringBoundLogger:
    """Return a bound structured logger tagged with component name."""
    return cast(structlog.typing.FilteringBoundLogger, structlog.get_logger(component=name))
