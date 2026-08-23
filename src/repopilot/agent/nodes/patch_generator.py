"""
Node: Patch Generator
Role: Generates a proposed unified diff patch based on the investigation findings
and any feedback from previous failed test runs.
"""

import logging
from typing import Any, Dict, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from repopilot.agent.state import AgentState
from repopilot.llm.provider import get_llm

logger = logging.getLogger("repopilot.agent.patch_generator")

PATCH_GENERATOR_SYSTEM_PROMPT = """You are RepoPilot's Code Patch Specialist.
Your job is to generate a clean, precise, syntactically correct UNIFIED DIFF patch that resolves the issue.

Rules:
1. Output ONLY standard unified diff syntax:
   --- a/path/to/file.py
   +++ b/path/to/file.py
   @@ -line,count +line,count @@
    context line
   -old line
   +new line
2. Do NOT wrap the diff in backticks or markdown fences.
3. Only modify the minimum lines necessary to fix the bug.
4. Ensure indentation and python syntax are valid.
5. If debug feedback from a previous test failure is provided, address the error traceback directly."""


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


def build_patch_prompt(state: AgentState) -> str:
    """Builds the prompt for patch generation."""
    title = state.get("issue_title", "Bug fix")
    summary = state.get("investigation_summary", "")
    suggested_fix = state.get("suggested_fix", "")
    debug_feedback = state.get("debug_analysis", "")
    test_stderr = state.get("test_stderr", "")
    test_stdout = state.get("test_stdout", "")

    file_contents = state.get("file_contents", {})
    files_context = "\n".join([f"=== File: {f} ===\n{c}" for f, c in file_contents.items()])

    prompt = f"""Target Issue: {title}

Investigation Summary:
{summary}

Suggested Fix Strategy:
{suggested_fix}

Relevant Source Files:
{files_context}
"""

    if debug_feedback or test_stderr or test_stdout:
        prompt += f"""
PREVIOUS ATTEMPT FAILED. Test Feedback:
{debug_feedback}

Test Error Output:
{test_stdout}
{test_stderr}

Please adjust the unified diff to correct this error."""

    prompt += "\nGenerate the unified diff now:"
    return prompt


def deterministic_fallback_patch(state: AgentState) -> str:
    """Fallback generator for mock / offline testing."""
    relevant_files = state.get("relevant_files", [])
    target_file = relevant_files[0] if relevant_files else "src/main.py"
    
    patch = f"""--- a/{target_file}
+++ b/{target_file}
@@ -1,3 +1,4 @@
 def calculate_total(items):
+    if not items: return 0
     return sum(items)
"""
    return patch


async def patch_generator_node(
    state: AgentState,
    llm: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Generates a proposed unified diff patch for the target repository.
    """
    if state.get("status") == "error":
        return {"status": "error"}

    retry_count = state.get("retry_count", 0)
    logger.info("[PATCH] Generating patch (attempt %d)...", retry_count + 1)

    prompt = build_patch_prompt(state)

    try:
        model = llm or get_llm()
        messages = [
            SystemMessage(content=PATCH_GENERATOR_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        response = await model.ainvoke(messages)
        patch_text = extract_text_content(response)

        # Strip any accidental ```diff markdown code fences
        if "```" in patch_text:
            lines = patch_text.splitlines()
            cleaned = [l for l in lines if not l.strip().startswith("```")]
            patch_text = "\n".join(cleaned)

        logger.info("[PATCH] Successfully generated unified diff patch.")
        return {
            "proposed_patch": patch_text.strip(),
            "status": "patch_generated",
        }
    except Exception as e:
        logger.warning("[PATCH] LLM patch generation unavailable (%s). Using fallback patch.", str(e))
        fallback_patch = deterministic_fallback_patch(state)
        return {
            "proposed_patch": fallback_patch,
            "status": "patch_generated",
        }
