"""Business Vetting Agent for SBA Commercial Loan Underwriting.

Conducts corporate background, Secretary of State legal standing, and UCC lien research on the borrower business entity.
"""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.tools import google_search

from ..config import get_agent_model
from ..prompts import COMPANY_RESEARCH_INSTRUCTION

company_research_agent = LlmAgent(
    name="company_research_agent",
    model=get_agent_model("COMPANY_RESEARCH"),
    instruction=COMPANY_RESEARCH_INSTRUCTION,
    tools=[google_search],
)

# Alias for business vetting
business_vetting_agent = company_research_agent