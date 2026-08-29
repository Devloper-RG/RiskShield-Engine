"""App assembly for the ACORD Research Agent.

Builds the ADK ``App`` whose root agent is the dynamic research workflow.
This is the entry point used by the ADK framework / CLI and by ``run.py``.

Run locally with:
    adk api_server  (or)
    python run.py
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from google.adk.apps import App

# Load GOOGLE_API_KEY etc. from .env if present.
load_dotenv()

from src.workflow.research_flow import build_research_workflow  # noqa: E402


def build_app() -> App:
    """Build the ACORD Research Agent App.

    The root of the app is the dynamic research workflow (a Workflow node).
    """
    workflow = build_research_workflow()
    return App(
        name="acord_research_agent",
        root_agent=workflow,
    )


app = build_app()


if __name__ == "__main__":
    # Show a quick summary when run directly.
    print("ACORD Research Agent App ready.")
    print(f"Root agent (workflow): {app.root_agent.name}")
    print(f"Edges: {[e for e in app.root_agent.edges]}")
    print("Set GOOGLE_API_KEY in .env and run `python run.py` to execute.")
