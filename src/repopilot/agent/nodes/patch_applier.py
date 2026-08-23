"""
Node: Patch Applier
Role: Applies proposed unified diff patches strictly inside the isolated workspace.
"""

import shutil
import logging
from pathlib import Path
from typing import Any, Dict, List
from repopilot.agent.state import AgentState
from repopilot.agent.patcher import apply_unified_diff, extract_file_diffs, PatchApplicationError
from repopilot.mcp.filesystem_server import PathSecurityError

logger = logging.getLogger("repopilot.agent.patch_applier")


async def patch_applier_node(state: AgentState) -> Dict[str, Any]:
    """
    Applies the generated unified diff patch strictly inside the isolated workspace.
    Resets candidate files to original baseline before applying each attempt.
    """
    if state.get("status") == "error":
        return {"status": "error"}

    patch_text = state.get("proposed_patch", "")
    workspace_path = state.get("isolated_workspace_path", "")
    orig_workspace = state.get("original_workspace_path", "")

    if not patch_text:
        logger.error("[PATCH] No proposed patch available to apply.")
        return {
            "status": "error",
            "errors": ["No proposed patch available to apply."],
        }

    if not workspace_path or not Path(workspace_path).exists():
        logger.error("[PATCH] Isolated workspace not found: '%s'", workspace_path)
        return {
            "status": "error",
            "errors": [f"Isolated workspace not found: '{workspace_path}'"],
        }

    # Reset target files from clean original repo before applying patch attempt
    if orig_workspace and Path(orig_workspace).exists():
        try:
            for rel_path, _ in extract_file_diffs(patch_text):
                orig_file = Path(orig_workspace) / rel_path
                target_file = Path(workspace_path) / rel_path
                if orig_file.exists() and orig_file.is_file():
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(orig_file, target_file)
        except Exception as e:
            logger.debug("Baseline file sync notice: %s", str(e))

    logger.info("[PATCH] Applying patch inside isolated workspace: %s", workspace_path)

    try:
        modified_files = apply_unified_diff(workspace_path, patch_text)
        logger.info("[PATCH] Successfully modified files: %s", modified_files)
        return {
            "modified_files": modified_files,
            "status": "patch_applied",
        }
    except PathSecurityError as e:
        logger.error("[PATCH] Security violation during patch application: %s", str(e))
        return {
            "status": "error",
            "errors": [f"Security Violation: {str(e)}"],
        }
    except PatchApplicationError as e:
        logger.warning("[PATCH] Patch application failed: %s", str(e))
        return {
            "status": "error",
            "errors": [f"Patch Application Error: {str(e)}"],
        }
    except Exception as e:
        logger.error("[PATCH] Unexpected error applying patch: %s", str(e), exc_info=True)
        return {
            "status": "error",
            "errors": [f"Failed to apply patch: {str(e)}"],
        }
