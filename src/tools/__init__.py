"""Research tool stubs for the ACORD Research Agent.

These tools are scaffolding placeholders. In a full implementation they
would perform real web research (via Google Search grounding) and return
structured evidence. For now they raise ``NotImplementedError`` so the
workflow skeleton is explicit about what needs to be built.
"""

from .company_research import company_research_tool
from .domain_research import domain_research_tool
from .exploratory import exploratory_research_tool

__all__ = [
    "company_research_tool",
    "domain_research_tool",
    "exploratory_research_tool",
]
