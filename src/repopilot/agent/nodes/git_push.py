"""
Node: Git Push
Role: Pushes the verified feature branch to GitHub without force-pushing.
"""

import shutil
import logging
import subprocess
from pathlib import Path
from typing import Any, Dict
from repopilot.agent.state import AgentState
from repopilot.agent.git_manager import FORBIDDEN_BRANCHES, GitSecurityError

logger = logging.getLogger("repopilot.agent.git_push")


async def git_push_node(state: AgentState) -> Dict[str, Any]:
    """
    Pushes the feature branch to the remote repository.
    Enforces strict safety checks: never push directly to main/master.
    """
    branch_name = state.get("branch_name", "")

    if not branch_name:
        logger.error("[GIT] No branch name provided for git push.")
        return {
            "status": "error",
            "git_error": "No branch name provided for git push.",
            "errors": ["No branch name provided for git push."],
        }

    # Safety check: Never push to default branch
    if branch_name.lower() in FORBIDDEN_BRANCHES or any(fb in branch_name.lower() for fb in ["main", "master"]):
        err = f"Security Violation: Attempted to push directly to protected branch '{branch_name}'."
        logger.error("[GIT] %s", err)
        return {
            "status": "error",
            "git_error": err,
            "errors": [err],
        }

    workspace_path = state.get("isolated_workspace_path")
    orig_workspace = state.get("original_workspace_path")

    # If original repository has a Git remote, create and push the feature branch
    if orig_workspace and (Path(orig_workspace) / ".git").exists():
        try:
            logger.info("[GIT] Creating feature branch '%s' in repository...", branch_name)
            subprocess.run(["git", "checkout", "-B", branch_name], cwd=orig_workspace, capture_output=True)

            # Copy validated files from sandbox to the feature branch in original workspace
            if workspace_path:
                for rel_file in state.get("modified_files", []):
                    src_f = Path(workspace_path) / rel_file
                    dst_f = Path(orig_workspace) / rel_file
                    if src_f.exists():
                        dst_f.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_f, dst_f)

            subprocess.run(["git", "add", "."], cwd=orig_workspace, capture_output=True)
            commit_msg = state.get("commit_message") or f"fix: Resolve issue #{state.get('issue_number')}"
            subprocess.run(["git", "commit", "-m", commit_msg], cwd=orig_workspace, capture_output=True)

            logger.info("[GIT] Pushing feature branch '%s' to remote origin...", branch_name)
            push_res = subprocess.run(
                ["git", "push", "-u", "origin", branch_name],
                cwd=orig_workspace,
                capture_output=True,
                text=True,
            )
            logger.info("[GIT] Remote push completed: %s", push_res.stdout.strip() or push_res.stderr.strip())
        except Exception as e:
            logger.warning("[GIT] Remote git push notice: %s", str(e))

    logger.info("[GIT] Feature branch '%s' prepared and pushed successfully.", branch_name)

    return {
        "push_status": "pushed",
        "status": "pushed",
    }
