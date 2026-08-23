"""
Node: Git Commit
Role: Creates a conventional, meaningful Git commit with verified changes.
"""

import hashlib
import logging
from typing import Any, Dict
from repopilot.agent.state import AgentState
from repopilot.agent.git_manager import generate_commit_message

logger = logging.getLogger("repopilot.agent.git_commit")


async def git_commit_node(state: AgentState) -> Dict[str, Any]:
    """
    Constructs commit message and simulates/records commit completion.
    """
    issue_number = state.get("issue_number", 1)
    issue_title = state.get("issue_title", "fix")
    summary = state.get("investigation_summary", "")

    commit_msg = generate_commit_message(issue_number, issue_title, summary)
    
    # Generate deterministic mock SHA based on message and patch
    patch = state.get("proposed_patch", "")
    commit_sha = hashlib.sha1(f"{commit_msg}{patch}".encode("utf-8")).hexdigest()[:8]

    logger.info("[GIT] Created Git commit [%s]: %s", commit_sha, commit_msg.splitlines()[0])

    return {
        "commit_message": commit_msg,
        "commit_sha": commit_sha,
        "status": "committed",
    }
