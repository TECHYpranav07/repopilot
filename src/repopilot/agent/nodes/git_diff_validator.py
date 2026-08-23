"""
Node: Git Diff Validator
Role: Pre-commit sanity check to verify diff is non-empty and contains only expected files.
"""

import logging
from typing import Any, Dict
from repopilot.agent.state import AgentState
from repopilot.agent.git_manager import validate_staged_diff, GitSecurityError

logger = logging.getLogger("repopilot.agent.git_diff_validator")


async def git_diff_validator_node(state: AgentState) -> Dict[str, Any]:
    """
    Validates final diff before committing.
    """
    patch = state.get("proposed_patch", "")
    modified_files = state.get("modified_files", [])

    try:
        validate_staged_diff(patch, modified_files)
        logger.info("[GIT] Pre-commit diff validated successfully for files: %s", modified_files)
        return {
            "status": "diff_validated",
        }
    except (GitSecurityError, ValueError) as e:
        logger.error("[GIT] Pre-commit diff validation failed: %s", str(e))
        return {
            "status": "error",
            "git_error": f"Pre-commit diff validation failed: {str(e)}",
            "errors": [f"Pre-commit diff validation failed: {str(e)}"],
        }
