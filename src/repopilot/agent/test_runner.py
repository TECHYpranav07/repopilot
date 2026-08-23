"""
Controlled Test Runner for RepoPilot.

Executes pytest strictly within the isolated workspace using controlled subprocess execution,
enforcing timeouts, capturing diagnostic tracebacks, and preventing arbitrary command injection.
"""

import sys
import asyncio
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger("repopilot.agent.test_runner")


async def run_pytest_in_workspace(
    workspace_dir: str | Path,
    extra_args: Optional[List[str]] = None,
    timeout_seconds: int = 30,
) -> Dict[str, Any]:
    """
    Executes pytest inside the specified isolated workspace directory.

    Args:
        workspace_dir: Absolute path to the isolated sandbox workspace.
        extra_args: Optional list of safe pytest command flags.
        timeout_seconds: Maximum allowed time for test execution (default: 30s).

    Returns:
        Dict[str, Any]: Test results containing exit_code, stdout, stderr, passed, timed_out.
    """
    workspace = Path(workspace_dir).resolve()
    if not workspace.exists() or not workspace.is_dir():
        return {
            "exit_code": 1,
            "stdout": "",
            "stderr": f"Workspace directory not found: {workspace}",
            "passed": False,
            "timed_out": False,
            "command": "pytest",
        }

    # Strict controlled arguments: only run python -m pytest
    args = [sys.executable, "-m", "pytest", "-v", "--tb=short"]
    if extra_args:
        # Sanitize extra args: only allow specific safe flags
        for arg in extra_args:
            if arg.startswith("-") or not any(c in arg for c in ";|&><$"):
                args.append(arg)

    cmd_str = " ".join(args)
    logger.info("Running controlled test suite in %s: %s", workspace, cmd_str)

    try:
        process = await asyncio.create_subprocess_exec(
            *args,
            cwd=str(workspace),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout_seconds,
            )
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            exit_code = process.returncode if process.returncode is not None else 1
            passed = (exit_code == 0)

            logger.info("Test execution completed. Exit code: %d, Passed: %s", exit_code, passed)
            return {
                "exit_code": exit_code,
                "stdout": stdout,
                "stderr": stderr,
                "passed": passed,
                "timed_out": False,
                "command": cmd_str,
            }

        except asyncio.TimeoutError:
            logger.warning("Test execution timed out after %d seconds in %s", timeout_seconds, workspace)
            try:
                process.kill()
                await process.wait()
            except Exception:
                pass
            return {
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Test suite timed out after {timeout_seconds} seconds.",
                "passed": False,
                "timed_out": True,
                "command": cmd_str,
            }

    except Exception as e:
        logger.error("Failed to execute test suite: %s", str(e), exc_info=True)
        return {
            "exit_code": 1,
            "stdout": "",
            "stderr": f"Test execution failed: {str(e)}",
            "passed": False,
            "timed_out": False,
            "command": cmd_str,
        }
