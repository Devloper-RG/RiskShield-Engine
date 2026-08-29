"""Exploratory research tool stub.

Performs open-ended / follow-up research on questions surfaced by the
gap analysis. It is the most flexible research agent and can chase
whatever unknown the Deep Thinker flags.
"""

from __future__ import annotations

from typing import Any

from ..schemas import ResearchOutput


def exploratory_research_tool(
    question: str,
    case_id: str = "",
    context: str = "",
) -> ResearchOutput:
    """Run exploratory research around a specific open question.

    Args:
        question: The open question / unknown to investigate.
        case_id: The case for which this research is being gathered.
        context: Optional surrounding context (e.g. prior findings).

    Returns:
        A ``ResearchOutput`` with evidence.

    TODO(IMPLEMENT): Replace the stub body with real research via Google
    Search grounding, structured into ``ResearchOutput``.
    """
    del case_id, context  # placeholder
    raise NotImplementedError(
        "exploratory_research_tool is a scaffold stub. Implement it using "
        "Google Search grounding (google.adk.tools.google_search) to "
        f"investigate: '{question}'."
    )


def make_exploratory_research_tool() -> Any:
    """Return the exploratory research callable (stub)."""
    return exploratory_research_tool
