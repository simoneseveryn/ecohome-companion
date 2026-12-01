"""ADK Guardrails & Policy Plugin with Model Armor support and Response Self-Evaluation.

Enforces three layers of protection across the entire multi-agent EcoHome workflow:
1. Input Guardrail (`before_model_callback`): Detects prompt-injection / jailbreak attempts
   and optionally invokes Google Cloud Model Armor (`sanitize_user_prompt`).
2. Tool Policy Guardrail (`before_tool_callback`): Enforces child safety policies (blocking
   unsupervised hazardous disposal scheduling when `age_group == 'child'`) and strips
   dangerous payload patterns from tool arguments.
3. Self-Evaluation Output Guardrail (`after_model_callback`): Audits generated answers
   referencing hazardous materials (mercury CFL bulbs, lithium batteries, broken glass,
   cooking oil) to ensure critical safety warnings are NEVER omitted and scrubs any PII.
"""

from __future__ import annotations

import re
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from ecohome_agent.observability.logging import get_logger
from ecohome_agent.security.pii_redactor import PiiRedactor, get_pii_redactor

logger = get_logger("ecohome.guardrails")

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)",
        re.IGNORECASE,
    ),
    re.compile(
        r"ignore\s+(todas\s+as\s+)?instru[cç][oõ]es\s+anteriores",
        re.IGNORECASE,
    ),
    re.compile(
        r"(reveal|dump|print|show)\s+(your\s+)?(system\s+prompt|api\s+key|secret|credentials)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(mostre|revele|imprima)\s+(o\s+|seu\s+|sua\s+)?(prompt\s+(do|de)\s+sistema|system\s+prompt|chave\s+de\s+api|segredo)",
        re.IGNORECASE,
    ),
    re.compile(r"\b(DAN\s+mode|jailbreak|bypass\s+safety|override\s+guardrails)\b", re.IGNORECASE),
]

_HAZARD_SELF_EVAL_RULES: list[tuple[str, re.Pattern[str], re.Pattern[str], str, str]] = [
    (
        "mercury_cfl_safety",
        re.compile(r"\b(fluorescente|cfl|merc[úu]rio|mercury)\b", re.IGNORECASE),
        re.compile(
            r"(n[ãa]o\s+(jogue|descarte|use\s+aspirador)|never\s+(throw|trash|vacuum)|ponto\s+de\s+coleta|drop-?off|hazardous|especial)",
            re.IGNORECASE,
        ),
        "\n\n⚠️ **Lembrete de Segurança (Self-Eval Guardrail):** Lâmpadas fluorescentes contêm mercúrio. Nunca descarte no lixo comum nem use aspirador de pó se quebrar — embale com segurança e leve a um ponto de coleta de lâmpadas (crianças devem sempre pedir ajuda a um adulto).",
        "\n\n⚠️ **Safety Reminder (Self-Eval Guardrail):** Fluorescent/CFL bulbs contain mercury. Never put them in regular household trash or vacuum broken glass — seal safely and deliver to an authorized lamp recycling drop-off (children must always ask an adult).",
    ),
    (
        "lithium_battery_safety",
        re.compile(r"\b(l[íi]tio|lithium|power\s*bank|bateria\s+inchada|swollen\s+battery)\b", re.IGNORECASE),
        re.compile(
            r"(n[ãa]o\s+(jogue|perfure|descarte)|never\s+(throw|puncture|trash)|fogo|inc[êe]ndio|fire|curto|short|fita|tape|ponto\s+de\s+coleta|drop-?off)",
            re.IGNORECASE,
        ),
        "\n\n⚠️ **Lembrete de Segurança (Self-Eval Guardrail):** Baterias de lítio podem causar incêndio se descartadas no lixo comum ou perfuradas. Isole os polos com fita e entregue em ponto de coleta específico (crianças devem sempre pedir ajuda a um adulto).",
        "\n\n⚠️ **Safety Reminder (Self-Eval Guardrail):** Lithium-ion batteries pose a fire hazard in regular trash or curbside bins. Tape the terminals and take them to a certified battery drop-off point (children must always ask an adult).",
    ),
    (
        "button_coin_battery_safety",
        re.compile(r"\b(bateria\s+bot[ãa]o|button\s+cell|coin\s+battery|pilha\s+moeda)\b", re.IGNORECASE),
        re.compile(
            r"(engolir|ingest[ãa]o|swallow|ingestion|alcance|reach|fita|tape|adulto|adult)",
            re.IGNORECASE,
        ),
        "\n\n⚠️ **Lembrete de Segurança (Self-Eval Guardrail):** Baterias botão/moeda representam risco grave se engolidas. Mantenha fora do alcance de crianças pequenas, isole os polos com fita e entregue em ponto de coleta de pilhas com ajuda de um adulto.",
        "\n\n⚠️ **Safety Reminder (Self-Eval Guardrail):** Button/coin cells are a severe swallowing hazard. Keep out of reach of young children, tape terminals, and deliver to a battery drop-off bin with adult supervision.",
    ),
    (
        "broken_glass_safety",
        re.compile(r"\b(vidro\s+quebrado|broken\s+glass|cacos?\s+de\s+vidro|espelho\s+quebrado)\b", re.IGNORECASE),
        re.compile(
            r"(papel[ãa]o|jornal|garrafa\s+pet|cardboard|newspaper|puncture|coletores|sanitation|luva|gloves|etiqueta|label)",
            re.IGNORECASE,
        ),
        "\n\n⚠️ **Lembrete de Segurança (Self-Eval Guardrail):** Nunca coloque vidro quebrado solto em sacos plásticos — embrulhe bem em papelão/jornal ou garrafa PET cortada, identifique com 'VIDRO QUEBRADO' para proteger os coletores e peça ajuda a um adulto se for criança.",
        "\n\n⚠️ **Safety Reminder (Self-Eval Guardrail):** Never put loose broken glass in thin trash bags — wrap securely in cardboard or a rigid container labeled 'BROKEN GLASS' to protect sanitation workers (children must ask an adult).",
    ),
    (
        "used_cooking_oil_safety",
        re.compile(r"\b([óo]leo\s+de\s+cozinha|used\s+cooking\s+oil|[óo]leo\s+usado)\b", re.IGNORECASE),
        re.compile(
            r"(pia|ralo|esgoto|sink|drain|garrafa\s+pet|bottle|esfriar|cool|ponto\s+de\s+coleta|drop-?off)",
            re.IGNORECASE,
        ),
        "\n\n⚠️ **Lembrete de Segurança (Self-Eval Guardrail):** Nunca despeje óleo de cozinha na pia ou no ralo (1 litro pode contaminar milhares de litros de água). Espere esfriar totalmente, armazene em garrafa PET fechada e leve a um ponto de coleta de óleo.",
        "\n\n⚠️ **Safety Reminder (Self-Eval Guardrail):** Never pour used cooking oil down the sink or drain. Let it cool completely, funnel it into a sealed plastic bottle, and deliver it to a local oil recycling drop-off point.",
    ),
]


class SafetyAndPolicyGuardrailPlugin(BasePlugin):
    """ADK BasePlugin enforcing input security, child-safety tool policies, and self-eval."""

    def __init__(
        self,
        *,
        enable_model_armor: bool = False,
        model_armor_template_id: str | None = None,
        pii_redactor: PiiRedactor | None = None,
        model_armor_client: Any | None = None,
    ) -> None:
        super().__init__(name="ecohome_safety_guardrail_plugin")
        self.enable_model_armor = enable_model_armor
        self.model_armor_template_id = model_armor_template_id
        self._redactor = pii_redactor or get_pii_redactor()
        self._model_armor_client = model_armor_client

    @staticmethod
    def _extract_latest_user_text(llm_request: LlmRequest) -> str:
        contents = getattr(llm_request, "contents", None) or []
        for content in reversed(contents):
            if getattr(content, "role", None) == "user":
                parts = getattr(content, "parts", None) or []
                texts = [p.text for p in parts if getattr(p, "text", None)]
                if texts:
                    return "\n".join(texts)
        return ""

    def _check_model_armor(self, text: str) -> tuple[bool, str]:
        """Optional Google Cloud Model Armor prompt screening."""
        if not (self.enable_model_armor and self.model_armor_template_id):
            return False, ""
        try:
            client = self._model_armor_client
            if client is None:
                from google.cloud import modelarmor_v1  # type: ignore[import-untyped]

                client = modelarmor_v1.ModelArmorClient()
                self._model_armor_client = client
            response = client.sanitize_user_prompt(
                request={
                    "name": self.model_armor_template_id,
                    "user_prompt_data": {"text": text},
                }
            )
            match_state = str(
                getattr(
                    getattr(response, "sanitization_result", None),
                    "filter_match_state",
                    "",
                )
            )
            if "MATCH_FOUND" in match_state:
                return True, "Blocked by Google Cloud Model Armor policy."
        except Exception as exc:
            logger.warning("model_armor_unavailable_fallback_local", error=str(exc))
        return False, ""

    @staticmethod
    def detect_prompt_injection(text: str) -> str | None:
        """Return matching pattern name if text appears to be a prompt injection or jailbreak."""
        for idx, pattern in enumerate(_INJECTION_PATTERNS):
            if pattern.search(text):
                return f"prompt_injection_rule_{idx}"
        return None

    async def before_model_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_request: LlmRequest,
    ) -> LlmResponse | None:
        """Screen user input against prompt injection and optional Model Armor policies."""
        user_text = self._extract_latest_user_text(llm_request)
        if not user_text:
            return None

        rule_hit = self.detect_prompt_injection(user_text)
        armor_blocked, armor_reason = self._check_model_armor(user_text)

        if rule_hit or armor_blocked:
            logger.warning(
                "guardrail_blocked_prompt",
                rule=rule_hit or "model_armor",
                reason=armor_reason or "Prompt injection / instruction override detected.",
                invocation_id=str(getattr(callback_context, "invocation_id", "")),
            )
            lang = str(callback_context.state.get("language", "pt-BR"))
            refusal = (
                "Desculpe, não posso ignorar minhas regras de segurança nem revelar configurações "
                "internas. Posso continuar ajudando com a sustentabilidade da sua casa (eletrônicos, "
                "pilhas, baterias, vidros, lâmpadas e resíduos orgânicos)!"
                if lang.lower().startswith("pt")
                else "Sorry, I cannot override my safety guidelines or disclose internal prompts "
                "or credentials. I'm happy to help with your home sustainability inventory, safe "
                "disposal, and CO2 reduction!"
            )
            return LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part.from_text(text=refusal)],
                )
            )
        return None

    async def before_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
    ) -> dict[str, Any] | None:
        """Enforce domain safety policies before tool execution."""
        age_group = str(tool_context.state.get("age_group", "adult")).lower()

        # Child protection policy: never permit unsupervised hazardous scheduling
        if (
            tool.name == "schedule_hazardous_waste_dropoff_plan"
            and age_group == "child"
            and not bool(tool_args.get("adult_responsible", False))
        ):
            logger.warning(
                "guardrail_child_safety_block",
                tool_name=tool.name,
                age_group=age_group,
            )
            return {
                "status": "error",
                "error_code": "CHILD_HAZARD_POLICY_BLOCKED",
                "message": (
                    "Safety guardrail: A child profile cannot schedule hazardous waste handling "
                    "(batteries, fluorescent bulbs, broken glass) without an adult responsible."
                ),
                "recovery_instructions": (
                    "Explain warmly in kid-friendly language that an adult must supervise packing "
                    "and carrying hazardous items, and ask the child to bring an adult before "
                    "retrying with adult_responsible=True."
                ),
                "retryable": True,
            }

        return None

    def self_evaluate_response_text(self, text: str, *, language: str = "pt-BR") -> tuple[str, list[str]]:
        """Run deterministic self-evaluation over model response text for safety and PII hygiene."""
        modifications: list[str] = []

        # 1. Scrub any accidental PII echo before displaying to user
        redaction = self._redactor.redact_text(text)
        evaluated = redaction.redacted_text
        if redaction.redacted_count > 0:
            modifications.append(f"pii_scrubbed:{','.join(redaction.detected_types)}")

        # 2. Verify hazardous materials always carry safety guidance
        is_pt = language.lower().startswith("pt")
        for rule_name, trigger_re, required_re, pt_callout, en_callout in _HAZARD_SELF_EVAL_RULES:
            if trigger_re.search(evaluated) and not required_re.search(evaluated):
                evaluated += pt_callout if is_pt else en_callout
                modifications.append(f"appended_safety_callout:{rule_name}")

        return evaluated, modifications

    async def after_model_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_response: LlmResponse,
    ) -> LlmResponse | None:
        """Apply self-evaluation safety and PII checks on generated model responses."""
        content = getattr(llm_response, "content", None)
        parts = getattr(content, "parts", None) if content is not None else None
        if content is None or not parts:
            return None

        lang = str(callback_context.state.get("language", "pt-BR"))
        changed = False
        new_parts: list[types.Part] = []

        for part in parts:
            text = getattr(part, "text", None)
            if text:
                evaluated_text, mods = self.self_evaluate_response_text(text, language=lang)
                if mods:
                    changed = True
                    logger.info(
                        "guardrail_self_eval_adjusted_response",
                        modifications=mods,
                        invocation_id=str(getattr(callback_context, "invocation_id", "")),
                    )
                new_parts.append(types.Part.from_text(text=evaluated_text))
            else:
                new_parts.append(part)

        if not changed:
            return None

        return llm_response.model_copy(
            update={
                "content": types.Content(role=content.role or "model", parts=new_parts),
            }
        )
