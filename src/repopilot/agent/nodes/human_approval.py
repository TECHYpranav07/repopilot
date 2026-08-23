"""
Node: Human Approval
Role: Gatekeeper node where execution halts for explicit human approval (APPROVE vs REJECT).
No Git or GitHub write operations occur unless explicit approval is granted.
"""

import logging
from typing import Any, Dict, Literal
from repopilot.agent.state import AgentState

logger = logging.getLogger("repopilot.agent.human_approval")


async def human_approval_node(state: AgentState) -> Dict[str, Any]:
    """
    Evaluates human approval status.
    If approval is not yet provided, marks the state as 'awaiting_approval'.
    """
    approved = state.get("human_approved")
    approval_status = state.get("approval_status", "pending")

    if approved is True or approval_status == "approved":
        logger.info("[APPROVAL] Human approval GRANTED (APPROVE). Proceeding to GitHub operations.")
        return {
            "status": "approved",
            "approval_status": "approved",
            "human_approved": True,
        }
    elif approved is False or approval_status == "rejected":
        logger.info("[APPROVAL] Human approval REJECTED. Halting workflow with zero Git changes.")
        return {
            "status": "rejected",
            "approval_status": "rejected",
            "human_approved": False,
        }

    logger.info("[APPROVAL] Checkpoint reached. Awaiting explicit human review (APPROVE / REJECT).")
    return {
        "status": "awaiting_approval",
        "approval_status": "pending",
    }


def route_after_approval(
    state: AgentState,
) -> Literal["git_branch_creator", "rejected"]:
    """
    Conditional edge router:
    - If approved -> proceed to Git branch creation and PR opening.
    - If rejected or pending -> stop execution immediately.
    """
    if state.get("human_approved") is True or state.get("approval_status") == "approved":
        return "git_branch_creator"
    return "rejected"


# Backward-compatible alias
check_human_decision = route_after_approval
