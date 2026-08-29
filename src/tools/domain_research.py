"""Domain research tool stub.

Researches the insurance domain / industry context relevant to the
ACORD case: regulatory landscape, market trends, risk categories,
underwriting standards, jurisdictional rules, etc.
"""

from __future__ import annotations

from typing import Any

from ..schemas import ResearchOutput


def domain_research_tool(
    domain: str,
    case_id: str = "",
    focus: str = "regulatory landscape, market trends, and risk categories",
) -> ResearchOutput:
    """Run domain research for an insurance/industry domain.

    Args:
        domain: The domain / industry to research (e.g. "commercial auto",
            "restaurant liability", "cyber").
        case_id: The case for which this research is being gathered.
        focus: Comma-separated research focus areas.

    Returns:
        A ``ResearchOutput`` with evidence.

    TODO(IMPLEMENT): Replace the stub body with real research via Google
    Search grounding, structured into ``ResearchOutput``.
    """
    del case_id, focus  # placeholder
    raise NotImplementedError(
        "domain_research_tool is a scaffold stub. Implement it using Google "
        "Search grounding (google.adk.tools.google_search) to gather "
        f"information about domain '{domain}'."
    )


def make_domain_research_tool() -> Any:
    """Return the domain research callable (stub)."""
    return domain_research_tool
