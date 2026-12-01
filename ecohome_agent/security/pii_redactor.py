"""Active PII redaction pipeline backed by Google Cloud DLP + deterministic local scrubbers.

Scrubs personally identifiable information (emails, phone numbers, Brazilian CPF/CEP,
US SSNs, payment card numbers, street addresses, and IP addresses) BEFORE text or
structured dicts enter JSON logs, traces, or long-term memory storage.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any


@dataclass(frozen=True)
class PiiRedactionResult:
    """Outcome of scrubbing text for personally identifiable information."""

    redacted_text: str
    redacted_count: int
    detected_types: list[str] = field(default_factory=list)
    engine: str = "local_deterministic"


# Ordered from most specific to most general to avoid partial overlaps
_PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "EMAIL_ADDRESS",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "BRAZIL_CPF",
        re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"),
        "[REDACTED_CPF]",
    ),
    (
        "US_SOCIAL_SECURITY_NUMBER",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "CREDIT_CARD_NUMBER",
        re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
        "[REDACTED_CREDIT_CARD]",
    ),
    (
        "PHONE_NUMBER",
        re.compile(
            r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,3}\)?[\s.-]?)\d{4,5}[\s.-]?\d{4}(?!\w)"
        ),
        "[REDACTED_PHONE]",
    ),
    (
        "BRAZIL_CEP",
        re.compile(r"\b\d{5}-\d{3}\b"),
        "[REDACTED_CEP]",
    ),
    (
        "STREET_ADDRESS",
        re.compile(
            r"\b(?:Rua|Avenida|Av\.|Travessa|Alameda|Street|St\.|Avenue|Ave\.|Road|Rd\.)\s+"
            r"[A-Za-zÀ-ÿ0-9\s.'-]{3,45},?\s*(?:n[º°]?\.?\s*)?\d{1,5}\b",
            re.IGNORECASE,
        ),
        "[REDACTED_ADDRESS]",
    ),
    (
        "IP_ADDRESS",
        re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
        "[REDACTED_IP]",
    ),
    (
        "API_KEY_OR_TOKEN",
        re.compile(r"\b(?:AIza[0-9A-Za-z_-]{20,}|sk-[0-9A-Za-z]{20,}|ya29\.[0-9A-Za-z_-]{20,})\b"),
        "[REDACTED_SECRET]",
    ),
]


class PiiRedactor:
    """Dual-backend PII redactor supporting Google Cloud DLP and deterministic regex scrubbing."""

    CLOUD_DLP_INFO_TYPES: tuple[str, ...] = (
        "EMAIL_ADDRESS",
        "PHONE_NUMBER",
        "PERSON_NAME",
        "STREET_ADDRESS",
        "BRAZIL_CPF_NUMBER",
        "US_SOCIAL_SECURITY_NUMBER",
        "CREDIT_CARD_NUMBER",
        "IP_ADDRESS",
    )

    def __init__(
        self,
        *,
        project_id: str | None = None,
        enable_cloud_dlp: bool = False,
        dlp_client: Any | None = None,
    ) -> None:
        self.project_id = project_id
        self.enable_cloud_dlp = enable_cloud_dlp
        self._dlp_client = dlp_client

    def _get_dlp_client(self) -> Any:
        if self._dlp_client is not None:
            return self._dlp_client
        from google.cloud import dlp_v2  # type: ignore[import-untyped]

        self._dlp_client = dlp_v2.DlpServiceClient()
        return self._dlp_client

    def redact_text(self, text: str) -> PiiRedactionResult:
        """Scrub PII from a text string using Cloud DLP (when enabled) + local deterministic rules."""
        if not text:
            return PiiRedactionResult(redacted_text=text, redacted_count=0)

        working = text
        detected_types: list[str] = []
        total_redactions = 0
        engine = "local_deterministic"

        # Optional Google Cloud Sensitive Data Protection (Cloud DLP) pass
        if self.enable_cloud_dlp and self.project_id:
            try:
                client = self._get_dlp_client()
                parent = f"projects/{self.project_id}"
                inspect_config: dict[str, Any] = {
                    "info_types": [{"name": t} for t in self.CLOUD_DLP_INFO_TYPES],
                }
                deidentify_config: dict[str, Any] = {
                    "info_type_transformations": {
                        "transformations": [
                            {
                                "primitive_transformation": {
                                    "replace_with_info_type_config": {}
                                }
                            }
                        ]
                    }
                }
                response = client.deidentify_content(
                    request={
                        "parent": parent,
                        "inspect_config": inspect_config,
                        "deidentify_config": deidentify_config,
                        "item": {"value": working},
                    }
                )
                dlp_text = response.item.value
                if dlp_text != working:
                    working = dlp_text
                    total_redactions += 1
                    detected_types.append("CLOUD_DLP_DEIDENTIFIED")
                engine = "cloud_dlp+local_deterministic"
            except Exception:
                # Fail-safe: always continue with deterministic local scrubbing
                engine = "local_deterministic_fallback"

        # Always apply deterministic local scrubbers so zero PII leaks even offline
        for pii_type, pattern, replacement in _PII_PATTERNS:
            working, count = pattern.subn(replacement, working)
            if count > 0:
                total_redactions += count
                if pii_type not in detected_types:
                    detected_types.append(pii_type)

        return PiiRedactionResult(
            redacted_text=working,
            redacted_count=total_redactions,
            detected_types=detected_types,
            engine=engine,
        )

    def scrub_structure(self, data: Any) -> Any:
        """Recursively redact PII across nested dicts, lists, tuples, and strings."""
        if isinstance(data, str):
            return self.redact_text(data).redacted_text
        if isinstance(data, dict):
            return {k: self.scrub_structure(v) for k, v in data.items()}
        if isinstance(data, list):
            return [self.scrub_structure(v) for v in data]
        if isinstance(data, tuple):
            return tuple(self.scrub_structure(v) for v in data)
        return data


@lru_cache(maxsize=1)
def get_pii_redactor() -> PiiRedactor:
    """Return a cached PiiRedactor configured from application settings."""
    from ecohome_agent.config.settings import get_settings

    settings = get_settings()
    return PiiRedactor(
        project_id=settings.google_cloud_project,
        enable_cloud_dlp=settings.enable_cloud_dlp,
    )
