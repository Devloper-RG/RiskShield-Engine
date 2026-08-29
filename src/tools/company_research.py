"""Company research tool stub.

Performs research on a company (or insured entity) named in the ACORD
case: financials, corporate structure, litigation, news, etc.

Grounding with Google Search is enabled via the Gemini built-in
``google_search`` tool on the research agent. This function is the
structured data-gathering equivalent that returns evidence.
"""

from __future__ import annotations

from typing import Any

from ..schemas import ResearchOutput


def company_research_tool(
    company_name: str,
    case_id: str = "",
    focus: str = "financials, corporate structure, and news",
) -> ResearchOutput:
    """Run company research for a given entity.

    Args:
        company_name: The company / insured entity to research.
        case_id: The case for which this research is being gathered.
        focus: Comma-separated research focus areas.

    Returns:
        A ``ResearchOutput`` with evidence.

    TODO(IMPLEMENT): Replace the stub body with real research. Use the
    research agent's Google Search grounding (``google_search`` tool) to
    query web sources, then structure the results into ``ResearchOutput``.
    """
    del case_id, focus  # placeholder
    raise NotImplementedError(
        "company_research_tool is a scaffold stub. Implement it using Google "
        "Search grounding (google.adk.tools.google_search) to gather "
        f"information about '{company_name}'."
    )


# Lightweight wrapper used by the research workflow node.
def make_company_research_tool() -> Any:
    """Return the company research callable (stub)."""
    return company_research_tool
