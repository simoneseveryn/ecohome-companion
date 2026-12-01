"""Secure secret retrieval backed by Google Cloud Secret Manager with env fallback.

Enforces zero hardcoded credentials across the entire repository:
- In cloud environments (`USE_SECRET_MANAGER=true` + `GOOGLE_CLOUD_PROJECT`),
  retrieves versioned secret payloads from Google Cloud Secret Manager via ADC /
  Workload Identity.
- In local development, falls back strictly to environment variables loaded from
  an untracked `.env` file (never committed to Git).
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any


class SecretResolutionError(RuntimeError):
    """Raised when a required secret cannot be resolved securely."""


class SecretProvider:
    """Secure secret loader supporting Google Cloud Secret Manager and env vars."""

    def __init__(
        self,
        *,
        project_id: str | None = None,
        use_secret_manager: bool = False,
        secret_manager_client: Any | None = None,
    ) -> None:
        self.project_id = project_id
        self.use_secret_manager = use_secret_manager
        self._client = secret_manager_client
        self._cache: dict[str, str] = {}

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        from google.cloud import secretmanager  # type: ignore[import-untyped]

        self._client = secretmanager.SecretManagerServiceClient()
        return self._client

    def get_secret(
        self,
        *,
        secret_name: str,
        env_var: str,
        version: str = "latest",
        required: bool = False,
        default: str | None = None,
    ) -> str | None:
        """Fetch a secret from Google Cloud Secret Manager or environment variables.

        Args:
            secret_name: Secret ID in Google Cloud Secret Manager (e.g., 'ecohome-gemini-api-key').
            env_var: Local environment variable fallback name (e.g., 'GOOGLE_API_KEY').
            version: Secret version alias or number (defaults to 'latest').
            required: If True, raises SecretResolutionError when no secret is available.
            default: Non-sensitive fallback default when `required=False`.

        Returns:
            The resolved secret string, or `default` if optional and absent.
        """
        cache_key = f"{secret_name}:{version}:{env_var}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        value: str | None = None

        if self.use_secret_manager and self.project_id:
            resource_name = (
                f"projects/{self.project_id}/secrets/{secret_name}/versions/{version}"
            )
            try:
                client = self._get_client()
                response = client.access_secret_version(request={"name": resource_name})
                value = response.payload.data.decode("utf-8").strip()
            except Exception as exc:
                # Fall back to env var only if explicitly present; otherwise raise if required
                env_fallback = os.getenv(env_var)
                if env_fallback:
                    value = env_fallback.strip()
                elif required:
                    raise SecretResolutionError(
                        f"Failed to resolve secret '{secret_name}' from Secret Manager "
                        f"and fallback env var '{env_var}' is unset: {exc}"
                    ) from exc

        if value is None:
            env_value = os.getenv(env_var)
            if env_value and env_value.strip():
                value = env_value.strip()

        if value is None:
            if required:
                raise SecretResolutionError(
                    f"Required secret '{secret_name}' is not configured. "
                    f"Set Secret Manager secret or export '{env_var}' locally."
                )
            return default

        self._cache[cache_key] = value
        return value

    def clear_cache(self) -> None:
        """Clear in-memory secret cache (useful for key rotation and tests)."""
        self._cache.clear()


@lru_cache(maxsize=1)
def get_secret_provider() -> SecretProvider:
    """Return a configured SecretProvider based on runtime settings."""
    from ecohome_agent.config.settings import get_settings

    settings = get_settings()
    return SecretProvider(
        project_id=settings.google_cloud_project,
        use_secret_manager=settings.use_secret_manager,
    )
