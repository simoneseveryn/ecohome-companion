"""FastAPI / Cloud Run HTTP server exposing EcoHome Companion and observability endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from google.genai import types
from pydantic import BaseModel, Field

from ecohome_agent.config.model_routing import ModelRouter
from ecohome_agent.memory.compaction import describe_compaction_strategy
from ecohome_agent.observability.tracing import get_tracer
from ecohome_agent.runner import EcoHomeRuntime, create_runtime
from ecohome_agent.schemas.models import export_all_tool_json_schemas

_runtime: EcoHomeRuntime | None = None
tracer = get_tracer("ecohome.server")


class ChatRequest(BaseModel):
    """Strict input payload for HTTP chat requests."""

    user_id: str = Field(default="family_user", min_length=1, max_length=64)
    session_id: str = Field(default="default_session", min_length=1, max_length=64)
    message: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    """Structured HTTP chat response including pending HITL confirmation flags."""

    session_id: str
    responses: list[dict[str, str]]
    pending_confirmations: list[dict[str, Any]] = Field(default_factory=list)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize and gracefully tear down EcoHomeRuntime."""
    global _runtime
    _runtime = create_runtime()
    try:
        yield
    finally:
        if _runtime is not None:
            await _runtime.shutdown()
            _runtime = None


fastapi_app = FastAPI(
    title="EcoHome Companion API",
    version="1.0.0",
    description=(
        "Inclusive multi-agent sustainability assistant (ages 10 to senior) built with "
        "Google ADK for household inventory, safe disposal, and CO2e reduction."
    ),
    lifespan=lifespan,
)


@fastapi_app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Cloud Run liveness and readiness probe endpoint."""
    return {"status": "ok", "service": "ecohome-companion"}


@fastapi_app.get("/metadata")
async def metadata() -> dict[str, Any]:
    """Expose model routing policy, compaction configuration, and tool JSON schemas."""
    router = ModelRouter()
    return {
        "service": "ecohome-companion",
        "model_routing": router.routing_table(),
        "compaction": describe_compaction_strategy(),
        "tool_schemas": list(export_all_tool_json_schemas().keys()),
    }


@fastapi_app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Invoke the multi-agent ADK runner inside a distributed OpenTelemetry root span."""
    if _runtime is None:
        raise HTTPException(status_code=503, detail="Agent runtime not initialized.")

    with tracer.start_as_current_span("http.post_chat") as span:
        span.set_attribute("ecohome.user_id", request.user_id)
        span.set_attribute("ecohome.session_id", request.session_id)

        content = types.Content(
            role="user",
            parts=[types.Part.from_text(text=request.message)],
        )
        responses: list[dict[str, str]] = []
        pending_confirmations: list[dict[str, Any]] = []

        async for event in _runtime.runner.run_async(
            user_id=request.user_id,
            session_id=request.session_id,
            new_message=content,
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if getattr(part, "text", None):
                        responses.append({"author": event.author, "text": str(part.text)})
                    func_call = getattr(part, "function_call", None)
                    if func_call and getattr(func_call, "name", "") == "adk_request_confirmation":
                        pending_confirmations.append(
                            {
                                "author": event.author,
                                "args": dict(func_call.args or {}),
                            }
                        )

        return ChatResponse(
            session_id=request.session_id,
            responses=responses,
            pending_confirmations=pending_confirmations,
        )
