"""Agent definitions for the ACORD Research Agent workflow.

Each module defines the agents/nodes that participate in the dynamic
workflow. The Deep Thinker (planner) uses ``ctx.run_node`` to dynamically
dispatch to the research agents.
"""

from .company_research import company_research_agent
from .deep_thinker import deep_thinker_agent
from .domain_research import domain_research_agent
from .evidence import evidence_processing_agent
from .exploratory import exploratory_research_agent
from .formatter import formatter_agent

__all__ = [
    "company_research_agent",
    "deep_thinker_agent",
    "domain_research_agent",
    "evidence_processing_agent",
    "exploratory_research_agent",
    "formatter_agent",
]
