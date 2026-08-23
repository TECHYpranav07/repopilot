"""
Node: Test Runner
Role: Executes the controlled pytest suite in the isolated sandbox workspace.
"""

import logging
from typing import Any, Dict
from repopilot.agent.state import AgentState
from repopilot.agent.test_runner import run_pytest_in_workspace

logger = logging.getLogger("repopilot.agent.test_runner_node")


async def test_runner_node(state: AgentState) -> Dict[str, Any]:
    """
    Runs pytest against the modified isolated workspace and captures results.
    """
    if state.get("status") == "error":
        return {"status": "error"}

    workspace_path = state.get("isolated_workspace_path", "")
    if not workspace_path:
        logger.error("[TEST] No isolated workspace configured for test execution.")
        return {
            "status": "error",
            "errors": ["No isolated workspace configured for test execution."],
            "test_passed": False,
        }

    logger.info("[TEST] Executing controlled pytest suite in isolated workspace: %s", workspace_path)

    test_res = await run_pytest_in_workspace(workspace_path, timeout_seconds=30)
    passed = test_res.get("passed", False)
    exit_code = test_res.get("exit_code", 1)

    logger.info("[TEST] Test run completed. Exit code: %d, Passed: %s", exit_code, passed)

    return {
        "test_command": test_res.get("command", "pytest"),
        "test_exit_code": exit_code,
        "test_stdout": test_res.get("stdout", ""),
        "test_stderr": test_res.get("stderr", ""),
        "test_passed": passed,
        "test_timed_out": test_res.get("timed_out", False),
        "status": "testing",
    }
