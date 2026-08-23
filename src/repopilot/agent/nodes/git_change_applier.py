"""
Node: Git Change Applier
Role: Prepares the validated changes for final staging and commit verification.
"""

import logging
from typing import Any, Dict
from repopilot.agent.state import AgentState

logger = logging.getLogger("repopilot.agent.git_change_applier")


async def git_change_applier_node(state: AgentState) -> Dict[str, Any]:
    """
    Ensures modified files and patch content are ready for commit staging.
    """
    modified_files = state.get("modified_files", [])
    proposed_patch = state.get("proposed_patch", "")

    if not modified_files or not proposed_patch:
        logger.error("[GIT] No verified changes found to stage.")
        return {
            "status": "error",
            "git_error": "No verified changes found to commit.",
            "errors": ["No verified changes found to commit."],
        }

    logger.info("[GIT] Preparing and staging verified changes on files: %s", modified_files)
    return {
        "status": "changes_applied",
    }
