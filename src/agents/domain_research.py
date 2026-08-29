"""Principal Background Vetting Agent for SBA Commercial Loan Underwriting.

Investigates 20%+ owners and officers for bankruptcies, civil litigation, federal debarments, and SBA eligibility.
"""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.tools import google_search

from ..config import get_agent_model
from ..prompts import DOMAIN_RESEARCH_INSTRUCTION

domain_research_agent = LlmAgent(
    name="domain_research_agent",
    model=get_agent_model("DOMAIN_RESEARCH"),
    instruction=DOMAIN_RESEARCH_INSTRUCTION,
    tools=[google_search],
)

# Alias for principal background vetting
principal_vetting_agent = domain_research_agent