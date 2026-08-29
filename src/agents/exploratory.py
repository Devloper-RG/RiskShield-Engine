"""Exploratory Research Agent.

Chases open-ended questions surfaced by the gap analysis. It is the most
flexible research node and can investigate whatever unknown the Deep
Thinker flags. Uses Grounding with Google Search.
"""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.tools import google_search

from ..config import get_agent_model
from ..prompts import EXPLORATORY_RESEARCH_INSTRUCTION

exploratory_research_agent = LlmAgent(
    name="exploratory_research_agent",
    model=get_agent_model("EXPLORATORY"),
    instruction=EXPLORATORY_RESEARCH_INSTRUCTION,
    tools=[google_search],
    mode="chat",
)
