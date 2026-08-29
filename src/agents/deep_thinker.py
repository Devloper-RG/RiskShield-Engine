"""Deep Thinker / Planner Agent.

This is the orchestrator / planner node. It is the only node that has a
global view of the case and the accumulated research. At each step it
decides:

- which research agent to dispatch next, and
- what payload/input to hand it.

It uses ``ctx.run_node(...)`` to *dynamically* invoke other agents at
runtime, and it manages the gap-analysis loop (max 5 iterations) and the
transition to the Human-in-the-Loop node.

The LLM-driven decision is implemented as a ``LlmAgent`` with a strict
``output_schema`` (a ``GapAnalysis`` decision). The actual dynamic
dispatch logic lives in the workflow node that wraps this agent
(see ``src/workflow/research_flow.py``).
"""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.planners.built_in_planner import BuiltInPlanner
from google.genai import types

from ..prompts import DEEP_THINKER_INSTRUCTION
from ..schemas import GapAnalysis


try:
    from ..config import get_agent_model
except ImportError:
    try:
        from src.config import get_agent_model
    except ImportError:
        from config import get_agent_model


def _planner_model() -> str:
    """Return the configured Gemini model for Deep Thinker from .env."""
    return get_agent_model("DEEP_THINKER")


# The planner agent. In the scaffolding, the dynamic dispatch is exercised
# through the workflow node; the LLM decision is structured via output_schema.
deep_thinker_agent = LlmAgent(
    name="deep_thinker",
    model=_planner_model(),
    instruction=DEEP_THINKER_INSTRUCTION,
    output_schema=GapAnalysis,
    # Use the model's built-in thinking feature for deeper reasoning.
    planner=BuiltInPlanner(
        thinking_config=types.ThinkingConfig(include_thoughts=True)
    ),
    # TODO: Wire the planner's decision into the dynamic dispatcher node.
)


async def main() -> None:
    """Standalone test runner for Deep Thinker Agent."""
    try:
        from ..utils.runner import run_agent_standalone
    except ImportError:
        from src.utils.runner import run_agent_standalone

    prompt = "Review ACORD Case 2025-0001: Insured Blue Ridge Logistics LLC (Commercial Auto)."
    await run_agent_standalone(
        agent=deep_thinker_agent,
        prompt=prompt,
        app_name="insurance_deep_thinker",
    )


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

