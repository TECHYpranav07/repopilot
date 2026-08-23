"""
Isolated Workspace Manager for RepoPilot.

Creates an isolated sandbox working copy of the target repository so the agent
can apply patches and run tests safely without modifying the original repository.
"""

import os
import shutil
import tempfile
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("repopilot.agent.workspace")

# Directories and files to ignore during workspace duplication
IGNORE_PATTERNS = shutil.ignore_patterns(
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "*.pyc",
    ".pytest_cache",
    ".mypy_cache",
    ".tox",
    "dist",
    "build",
    "*.egg-info",
)


def create_isolated_workspace(source_dir: str | Path) -> Path:
    """
    Creates an isolated copy of the source repository in a temporary directory.

    Args:
        source_dir: Path to the original repository.

    Returns:
        Path: Path to the newly created isolated workspace directory.
    """
    src = Path(source_dir).resolve()
    if not src.exists() or not src.is_dir():
        raise FileNotFoundError(f"Source repository directory not found: {source_dir}")

    temp_dir = tempfile.mkdtemp(prefix="repopilot_sandbox_")
    dest = Path(temp_dir).resolve()

    logger.info("Cloning source repo '%s' into isolated sandbox '%s'", src, dest)
    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=IGNORE_PATTERNS)

    return dest


def cleanup_isolated_workspace(workspace_path: Optional[str | Path]) -> None:
    """
    Safely removes the isolated workspace directory after task completion.
    """
    if not workspace_path:
        return

    path = Path(workspace_path).resolve()
    if path.exists() and "repopilot_sandbox_" in path.name:
        try:
            logger.info("Cleaning up isolated workspace: %s", path)
            shutil.rmtree(path, ignore_errors=True)
        except Exception as e:
            logger.warning("Failed to clean up isolated workspace '%s': %s", path, str(e))
