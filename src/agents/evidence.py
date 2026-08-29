"""Evidence Processing Agent.

Builds a holistic profile from all accumulated research evidence,
human feedback, and the canonical ACORD case. It synthesizes the various
research outputs into a single coherent risk/underwriting profile.
"""

from __future__ import annotations

from google.adk.agents import LlmAgent

from ..config import get_agent_model
from ..prompts import EVIDENCE_PROCESSING_INSTRUCTION
from ..schemas import Profile

evidence_processing_agent = LlmAgent(
    name="evidence_processing_agent",
    model=get_agent_model("EVIDENCE"),
    instruction=EVIDENCE_PROCESSING_INSTRUCTION,
    output_schema=Profile,
    mode="chat",
)
