"""Workflow orchestration for the ACORD Research Agent.

Implements the dynamic workflow graph using ADK 2.0's ``Workflow`` and
``ctx.run_node`` mechanism. The Deep Thinker/Planner dynamically decides
which research agent to dispatch next and what payload to hand it.
"""

from .research_flow import build_research_workflow

__all__ = ["build_research_workflow"]
