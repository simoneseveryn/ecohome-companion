# EcoHome Companion — System Architecture & AgentOps Deep Dive

This document details how **EcoHome Companion** satisfies modern AgentOps engineering standards across tools, memory, multi-agent orchestration, observability, security, and IaC.

---

## 1. Multi-Agent Topology (`ecohome_agent/agent.py`)

Rather than stuffing inventory management, carbon accounting, hazardous safety compliance, and age-adaptive coaching into a single monolithic prompt, EcoHome Companion separates responsibilities cleanly using Google ADK primitives:

1. **`eco_home_coordinator` (`LlmAgent`, Fast Tier — `gemini-2.5-flash`)**
   - Enforces the `COORDINATOR_CONSTITUTION`.
   - Captures and persists the user's inclusive profile (`set_household_accessibility_profile`) into shared `session.state`.
   - Routes requests cleanly to the most suitable specialist.
2. **`inventory_manager_agent` (`LlmAgent`, Fast Tier — `gemini-2.5-flash`)**
   - Manages CRUD operations over the persistent `HouseholdInventoryStore`.
   - Protects permanent deletions via ADK `FunctionTool(remove_household_item_from_inventory, require_confirmation=True)` and `tool_context.request_confirmation()`.
3. **`sustainability_plan_pipeline` (`SequentialAgent`)**
   - **Stage 1 — `carbon_auditor_agent` (Reasoning Tier — `gemini-2.5-pro`):** Computes annual household $\text{CO}_2\text{e}$ breakdown, simulates multi-year swaps, and writes structured audit findings to `session.state["carbon_audit"]`.
   - **Stage 2 — `disposal_safety_specialist_agent` (Fast Tier — `gemini-2.5-flash`):** Audits every inventory item for physical hazards (lithium fire risk, button-cell ingestion risk, fluorescent mercury vapor, broken glass shards, cooking oil pollution), enforces adult HITL confirmation on hazardous drop-off scheduling, and writes to `session.state["safety_protocol"]`.
   - **Stage 3 — `inclusive_coach_agent` (Fast Tier — `gemini-2.5-flash`):** Reads `{carbon_audit}` and `{safety_protocol}` and generates a bilingual, age-adapted checklist (`child` 10–14, `adult` 15–64, or `senior` 65+).
4. **`quick_eco_guide_agent` (`LlmAgent`, Fast Tier — `gemini-2.5-flash`)**
   - Fast-path specialist for rapid single-item questions ("how do I dispose of a broken fluorescent bulb?").

---

## 2. Strategic Model Routing (`ecohome_agent/config/model_routing.py`)

| Task Profile | Model Tier | Default Model | Rationale |
| :--- | :--- | :--- | :--- |
| `coordinator_triage` | Fast | `gemini-2.5-flash` | Low-latency intent routing and greeting |
| `inventory_crud` | Fast | `gemini-2.5-flash` | High-throughput structured tool calls |
| `quick_disposal_lookup` | Fast | `gemini-2.5-flash` | Instant safety lookup for single items |
| `safety_protocol_check` | Fast | `gemini-2.5-flash` | Deterministic rule and hazard retrieval |
| `inclusive_coaching` | Fast | `gemini-2.5-flash` | Tone adaptation across Child/Adult/Senior modes |
| `carbon_footprint_planning` | Reasoning | `gemini-2.5-pro` | Multi-item CO₂e trade-off modeling and ranking |
| `self_evaluation_judge` | Reasoning | `gemini-2.5-pro` | High-precision rubric evaluation |

---

## 3. Context, Persistence & Async Memory

- **Short-Term Session Persistence:** `DatabaseSessionService` (`sqlite+aiosqlite` locally; Cloud SQL PostgreSQL `postgresql+asyncpg` in GCP).
- **Structured & Semantic Domain Persistence:** `HouseholdInventoryStore` (SQLite) + `SustainabilityKnowledgeStore` (normalized TF-IDF cosine retriever locally, Vertex AI Search adapter in GCP).
- **History Compaction & Caching:** ADK `EventsCompactionConfig` (`compaction_interval`, `overlap_size`, `token_threshold`, `event_retention_size`) + `ContextCacheConfig` + deterministic `TokenAwareHistoryCompactor`.
- **Non-Blocking Async Long-Term Memory:** `BackgroundMemoryPlugin` triggers `AsyncMemoryConsolidator.schedule_session_consolidation(session)` via `asyncio.create_task()` after root-agent completion. Every turn is scrubbed through `PiiRedactor` **before** calling `memory_service.add_session_to_memory()` (`VertexAiMemoryBankService` in GCP or local SQLite journal).

---

## 4. Security, Guardrails & Human-in-the-Loop

1. **Zero Hardcoded Secrets (`ecohome_agent/security/secrets.py`):** `SecretProvider` pulls secrets from Google Cloud Secret Manager in production and falls back only to local environment variables (`.env` is gitignored).
2. **Active PII Redaction (`ecohome_agent/security/pii_redactor.py`):** Supports Google Cloud DLP (`deidentify_content`) layered with deterministic regex scrubbing (emails, CPF, SSN, phones, credit cards, CEP, street addresses, IPs, tokens). Enforced on **both** `structlog` logs and async memory consolidation.
3. **Policy & Self-Evaluation Plugin (`ecohome_agent/plugins/guardrails.py`):**
   - `before_model_callback`: Prompt-injection / jailbreak interception + optional Google Cloud Model Armor screening.
   - `before_tool_callback`: Blocks child profiles from scheduling unsupervised hazardous waste handling.
   - `after_model_callback`: Deterministic self-evaluation verifying hazardous-material responses always contain critical safety warnings and zero PII leaks.
4. **Human-in-the-Loop Resumability (`ResumabilityConfig(is_resumable=True)`):** Both `remove_household_item_from_inventory` and `schedule_hazardous_waste_dropoff_plan` pause execution via `tool_context.request_confirmation()` until a human explicitly approves or cancels.

---

## 5. Observability & Distributed Tracing

- **Structured JSON Logging (`ecohome_agent/observability/logging.py`):** `structlog` JSON processor injecting Cloud Logging `severity`, UTC ISO timestamp, OpenTelemetry `trace_id`/`span_id`, and active PII redaction.
- **Intent vs. Outcome Capture (`ecohome_agent/plugins/observability_plugin.py`):** Every tool and agent turn emits paired pre-execution (`tool_execution_intent`) and post-execution (`tool_execution_outcome`) structured events recording `intended_action`, `actual_status`, `intent_matched_outcome`, `error_code`, and `duration_ms`.
- **Distributed Tracing (`ecohome_agent/observability/tracing.py`):** OpenTelemetry `TracerProvider` linking spans from HTTP `/chat` -> agent turns -> tool calls -> async memory consolidation, exporting to Google Cloud Trace (`CloudTraceSpanExporter`) or OTLP.
