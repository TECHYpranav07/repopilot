"""
Node: Debug Analyzer
Role: Analyzes failed test output and stack traces to guide the next patch iteration.
"""

import logging
from typing import Any, Dict, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from repopilot.agent.state import AgentState
from repopilot.llm.provider import get_llm

logger = logging.getLogger("repopilot.agent.debug_analyzer")

DEBUG_ANALYZER_PROMPT = """You are RepoPilot's Root-Cause Debugger.
A previously applied code patch failed unit testing.

Your task is to:
1. Examine the test error traceback (stdout/stderr).
2. Compare it with the patch that was applied.
3. Identify exactly why the patch failed or introduced a regression.
4. Provide precise, actionable instructions for how the patch generator must revise the code."""


def extract_text_content(response: Any) -> str:
    """Extracts plain text from either string, list-of-dicts, or message response objects."""
    content = response.content if hasattr(response, "content") else response
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(item["text"])
        return "\n".join(parts)
    return str(content)


async def debug_analyzer_node(
    state: AgentState,
    llm: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Diagnoses test failures and formulates corrective instructions for the next patch.
    """
    retry_count = state.get("retry_count", 1)
    max_retries = state.get("max_retries", 3)
    stdout = state.get("test_stdout", "")
    stderr = state.get("test_stderr", "")
    patch = state.get("proposed_patch", "")

    logger.info("[DEBUG] Analyzing test failure for retry attempt %d/%d", retry_count, max_retries)

    user_prompt = f"""Failed Patch:
{patch}

Test stdout:
{stdout}

Test stderr:
{stderr}

Provide debugging insights to correct the patch:"""

    try:
        model = llm or get_llm()
        messages = [
            SystemMessage(content=DEBUG_ANALYZER_PROMPT),
            HumanMessage(content=user_prompt),
        ]
        response = await model.ainvoke(messages)
        analysis_text = extract_text_content(response)

        logger.info("[DEBUG] Generated debug analysis recommendations for attempt %d", retry_count)
        return {
            "debug_analysis": analysis_text,
            "status": "debugging",
        }
    except Exception as e:
        logger.warning("[DEBUG] LLM debug analysis unavailable (%s). Using fallback summary.", str(e))
        error_summary = stderr.strip() or stdout.strip() or "Test failed with non-zero exit code."
        fallback_msg = f"Test failure on attempt {retry_count}: {error_summary[:200]}. Ensure inputs and syntax are handled."
        return {
            "debug_analysis": fallback_msg,
            "status": "debugging",
        }
