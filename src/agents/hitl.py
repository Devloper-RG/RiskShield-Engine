"""Human-in-the-Loop node.

This node pauses the workflow to obtain human review of the researched
data, explicit research directions, and any additional missing info.
It uses the ADK ``request_input`` tool to interrupt execution and wait
for the user, then resumes with ``rerun_on_resume=True``.

In the workflow this acts as a gate after the research/gap loop and can
loop back to the Deep Thinker if the user identifies remaining gaps.
"""

from __future__ import annotations

from google.adk.tools import request_input

from ..schemas import HumanFeedback


async def human_in_the_loop_review(
    case_id: str,
    summary: str,
) -> HumanFeedback:
    """Ask the user to review researched data and provide direction.

    Args:
        case_id: The case under review.
        summary: A summary of the researched data so far.

    Returns:
        A ``HumanFeedback`` containing the user's approval, comments, and
        any additional info.

    TODO(IMPLEMENT): Wire the ``request_input`` tool to gather structured
    approval. The current scaffold returns a default feedback object and
    is a placeholder for the real interactive review.
    """
    # ADK's request_input interrupts the agent and asks the user for input.
    # Example (to enable in a real implementation):
    #   answer = await request_input(
    #       prompt="Please review the research and provide feedback.",
    #   )
    #   return HumanFeedback(comments=answer)
    del case_id, summary  # placeholder
    raise NotImplementedError(
        "human_in_the_loop_review is a scaffold stub. Implement it with the "
        "ADK request_input tool to collect structured HumanFeedback."
    )


# The node is defined at the workflow level (see src/workflow/research_flow.py)
# so it can access ctx for request_input. This module exposes the underlying
# logic stub.
human_in_the_loop_node = human_in_the_loop_review
