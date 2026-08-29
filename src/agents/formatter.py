"""Formatter Agent.

Turns the final holistic profile into the desired structured JSON output,
including a confidence estimate and metadata. This is the final node in
the pipeline.
"""

from __future__ import annotations

from google.adk.agents import LlmAgent

from ..config import get_agent_model
from ..prompts import FORMATTER_INSTRUCTION
from ..schemas import FormattedOutput

formatter_agent = LlmAgent(
    name="formatter_agent",
    model=get_agent_model("FORMATTER"),
    instruction=FORMATTER_INSTRUCTION,
    output_schema=FormattedOutput,
    mode="chat",
)
