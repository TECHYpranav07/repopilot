"""
Node: Git Branch Creator
Role: Generates standardized, predictable branch names and validates against protected branches.
"""

import logging
from typing import Any, Dict
from repopilot.agent.state import AgentState
from repopilot.agent.git_manager import generate_branch_name, GitSecurityError

logger = logging.getLogger("repopilot.agent.git_branch_creator")


async def git_branch_creator_node(state: AgentState) -> Dict[str, Any]:
    """
    Generates and sets the feature branch name for the Pull Request.
    """
    issue_number = state.get("issue_number", 1)
    issue_title = state.get("issue_title", "fix")

    try:
        branch_name = generate_branch_name(issue_number, issue_title)
        logger.info("[GIT] Generated feature branch name: %s", branch_name)
        return {
            "branch_name": branch_name,
            "status": "branch_created",
        }
    except GitSecurityError as e:
        logger.error("[GIT] Security violation generating branch: %s", str(e))
        return {
            "status": "error",
            "git_error": str(e),
            "errors": [str(e)],
        }
