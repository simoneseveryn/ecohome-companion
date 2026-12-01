"""Friendly bilingual interactive CLI for EcoHome Companion (ages 10 to senior)."""

from __future__ import annotations

import asyncio
import sys

from google.genai import types

from ecohome_agent.runner import create_runtime


async def run_interactive_cli(
    *,
    user_id: str = "family_member",
    session_id: str = "home_session_1",
) -> None:
    """Run an interactive bilingual sustainability chat session in the terminal."""
    runtime = create_runtime()
    sys.stdout.write(
        "\n🌿 EcoHome Companion (PT-BR / EN)\n"
        "Conte o que você usa em casa (eletrônicos, pilhas, baterias, vidros, lâmpadas, "
        "lixo orgânico) ou diga sua faixa etária (criança 10+, adulto, idoso).\n"
        "Type 'exit' or 'sair' to finish.\n\n"
    )
    sys.stdout.flush()

    try:
        while True:
            try:
                user_text = input("You > ").strip()
            except (EOFError, KeyboardInterrupt):
                break

            if not user_text:
                continue
            if user_text.lower() in {"exit", "quit", "sair"}:
                break

            content = types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_text)],
            )
            async for event in runtime.runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=content,
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "text", None):
                            sys.stdout.write(f"\nEcoHome ({event.author}) > {part.text}\n\n")
                            sys.stdout.flush()
    finally:
        await runtime.shutdown()


def main() -> None:
    """CLI entrypoint registered in pyproject.toml (`ecohome`)."""
    asyncio.run(run_interactive_cli())


if __name__ == "__main__":
    main()
