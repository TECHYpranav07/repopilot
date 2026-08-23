"""
Node: Validator
Role: Checks test results and routes execution to Human Review (if passed)
or Debug Analysis retry loop (if failed and under retry limit).
"""

import logging
from typing import Any, Dict, Literal
from repopilot.agent.state import AgentState

logger = logging.getLogger("repopilot.agent.validator")


async def validator_node(state: AgentState) -> Dict[str, Any]:
    """
    Evaluates test results and increments retry counters when tests fail.
    """
    if state.get("status") == "error":
        return {"status": "error"}

    test_passed = state.get("test_passed", False)
    current_retry = state.get("retry_count", 0)

    if not test_passed:
        current_retry += 1
        logger.info("[TEST] Test suite failed. Incrementing retry count to %d", current_retry)
    else:
        logger.info("[TEST] Test suite passed successfully!")

    return {
        "retry_count": current_retry,
        "status": "validated",
    }


def should_continue_debugging(
    state: AgentState,
) -> Literal["human_approval", "debug_analyzer", "failed"]:
    """
    Conditional edge router:
    - If status is error -> fail immediately.
    - If tests passed -> proceed to human approval checkpoint.
    - If tests failed and retries < max_retries -> route to debug analyzer retry loop.
    - If tests failed and retries >= max_retries -> route to failed/stop.
    """
    if state.get("status") == "error":
        return "failed"

    test_passed = state.get("test_passed", False)
    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 3)

    if test_passed:
        return "human_approval"
    elif retry_count < max_retries:
        return "debug_analyzer"
    else:
        return "failed"
