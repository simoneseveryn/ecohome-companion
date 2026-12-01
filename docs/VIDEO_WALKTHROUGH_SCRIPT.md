# EcoHome Companion — English Video Walkthrough Script (3–4 Minutes)

> **Tip:** The AI in 5 Days Assessment Agent evaluates optional YouTube videos in **English**. Keep the recording crisp (3–4 minutes), show the repository structure, highlight the AgentOps rubric elements in code, and demonstrate at least two age personas live in `adk web`.

---

## 🎬 Segment 1: Problem & Inclusive Solution (0:00 – 0:45)

**On Screen:** `README.md` (Problem Statement + Mermaid Architecture Diagram)

> "Hi everyone! Today I'm presenting **EcoHome Companion**, built for the **Agents for Good** track using the **Google Agent Development Kit (ADK)**.
>
> Everyday households produce preventable carbon emissions and hazardous waste across five common streams: **electronics**, **batteries and cells**, **glass**, **light bulbs**, and **organic waste**. Families want to do the right thing, yet sustainability guides are fragmented, hard to personalize, and rarely accessible across generations.
>
> **EcoHome Companion** solves this by maintaining a persistent inventory of what a family actually uses at home, quantifying real annual $\text{CO}_2\text{e}$ emissions and swap savings, enforcing physical safety rules for hazardous items like mercury CFL bulbs and lithium batteries, and dynamically adapting its tone and instructions for **anyone from a 10-year-old child to a senior citizen** — in both English and Portuguese."

---

## 🏗️ Segment 2: Architecture & AgentOps Highlights (0:45 – 2:00)

**On Screen:** Open `ecohome_agent/agent.py`, `config/model_routing.py`, `plugins/guardrails.py`, `plugins/observability_plugin.py`, and `infra/terraform/`

> "Let's walk through the production AgentOps patterns in the code:
>
> 1. **Multi-Agent Orchestration & Model Routing (`agent.py`, `model_routing.py`):** Instead of a monolithic prompt, our `eco_home_coordinator` delegates to an `inventory_manager_agent`, a low-latency `quick_eco_guide_agent`, and a 3-stage `SequentialAgent` pipeline (`sustainability_plan_pipeline`). Our `ModelRouter` routes fast triage, inventory CRUD, and coaching to **Gemini 2.5 Flash**, while reserving **Gemini 2.5 Pro** for multi-item carbon footprint modeling.
> 2. **Strict Tools, Guided Errors & HITL (`schemas/models.py`, `tools/`):** Every tool has descriptive naming, comprehensive docstrings, Pydantic v2 input/output JSON schemas, and structured `ToolErrorResponse` recovery hints paired with `ReflectAndRetryToolPlugin`. High-stakes actions — permanently deleting inventory items and scheduling hazardous waste drop-offs — pause execution via ADK `ResumabilityConfig` and `tool_context.request_confirmation()` for explicit human approval.
> 3. **Context, Memory & Privacy (`memory/`, `security/`):** Sessions persist via `DatabaseSessionService` (SQLite locally, Cloud SQL PostgreSQL in GCP), context bloat is controlled via ADK `EventsCompactionConfig`, and long-term memory consolidation runs asynchronously in background `asyncio` tasks — with active **PII redaction** (Google Cloud DLP + deterministic regex) scrubbing both JSON logs and memory storage.
> 4. **Observability, Guardrails & IaC (`plugins/`, `observability/`, `infra/terraform/`):** Our global `ObservabilityPlugin` records paired *intent* before execution and *actual outcome* after execution in structured JSON logs correlated with **OpenTelemetry** spans exported to Cloud Trace. `SafetyAndPolicyGuardrailPlugin` blocks prompt injection (with optional Model Armor), enforces child supervision rules, and self-evaluates hazardous-material answers. Finally, `infra/terraform/` provisions Cloud Run, Vertex AI Agent Engine, Cloud SQL, and Secret Manager with zero hardcoded secrets, backed by GitHub Actions CI/CD and an ADK golden evaluation suite."

---

## 💻 Segment 3: Live Demo Across Generations (2:00 – 3:30)

**On Screen:** `adk web .` (or CLI) + terminal running `pytest tests/ -v` and `python eval/run_eval.py --offline`

1. **Demo 1 — 10-Year-Old Child Persona:**
   - Prompt: *"Hi! I'm 10 years old and I found old AA batteries and a broken fluorescent light bulb in our garage. Can I throw them in the trash?"*
   - Show: Coordinator calls `set_household_accessibility_profile(age_group="child")` → transfers to `quick_eco_guide_agent` → explains clearly in fun kid-friendly tone **NEVER** to touch broken mercury bulbs or toss batteries in regular trash, and immediately tells them to call an adult.

2. **Demo 2 — Household Inventory + CO₂ Audit + Senior Persona:**
   - Prompt: *"I'm 72 years old. At home we have 6 incandescent light bulbs, 10 glass food jars, and about 3 kg per week of organic kitchen scraps. Please save them and give me a calm step-by-step carbon reduction plan."*
   - Show: `inventory_manager_agent` persists items → `sustainability_plan_pipeline` runs `carbon_auditor_agent` (Gemini Pro calculates annual kg $\text{CO}_2\text{e}$ & trees-planted analogies) → `disposal_safety_specialist_agent` → `inclusive_coach_agent` outputs calm, numbered, fall-safe steps (never climbing unstable stools for bulbs).

3. **Demo 3 — Automated Tests & Offline Golden Eval:**
   - Run in terminal:
     ```bash
     pytest tests/ -v
     python eval/run_eval.py --offline
     ```
   - Show all tests and golden regression cases passing green with zero hardcoded secrets.

---

## ✅ Segment 4: Closing (3:30 – 3:50)

**On Screen:** GitHub repository root & CI green badge

> "Everything is open-source, strictly synthetic, cleanly tested, and deployable via Terraform, `adk deploy`, or `agents-cli`. Thanks for watching, and let's make every home a little greener and safer for every generation!"
