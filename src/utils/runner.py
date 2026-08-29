"""Shared runner utility for executing ADK agents standalone for testing and debugging."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part


async def run_agent_standalone(
    agent: LlmAgent,
    prompt: str,
    app_name: str = "agent_test",
    user_id: str = "test_user",
    session_id: str = "test_session",
    output_dir: Path | str = Path("research_logs"),
) -> str:
    """Run an ADK agent standalone with streaming logs and JSON file output.

    Args:
        agent: The LlmAgent instance to execute.
        prompt: The user prompt to send to the agent.
        app_name: Application identifier.
        user_id: User ID for the session.
        session_id: Session ID.
        output_dir: Directory where JSON run log will be saved.

    Returns:
        The final text response from the agent.
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=agent,
        app_name=app_name,
        session_service=session_service,
    )

    message = Content(
        role="user",
        parts=[Part(text=prompt)],
    )

    print(f"\n[Runner] Executing Agent: '{agent.name}' (Model: {agent.model})...\n")

    final_response = ""
    events: list[Any] = []

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
    ):
        try:
            events.append(event.model_dump(mode="json"))
        except Exception:
            try:
                events.append(event.model_dump())
            except Exception:
                events.append(str(event))

        if event.is_final_response():
            print("=" * 80)
            print("FINAL RESPONSE")
            print("=" * 80)
            if event.content:
                for part in event.content.parts:
                    if getattr(part, "text", None):
                        print(part.text)
                        final_response += part.text + "\n"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_data = {
        "agent": agent.name,
        "model": str(agent.model),
        "timestamp": timestamp,
        "prompt": prompt,
        "response": final_response,
        "events": events,
    }

    log_file = out_path / f"{agent.name}_{timestamp}.json"
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(log_data, f, indent=2, ensure_ascii=False)

    print(f"\n[Runner] Output log saved to: {log_file.resolve()}")
    return final_response
