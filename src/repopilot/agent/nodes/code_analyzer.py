"""
Node: Code Analyzer
Role: Ingests issue details and retrieved file contents to form a diagnosis and suggested fix.
"""

import logging
from typing import Any, Dict, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from repopilot.agent.state import AgentState
from repopilot.llm.provider import get_llm

logger = logging.getLogger("repopilot.agent.code_analyzer")

ANALYSIS_SYSTEM_PROMPT = """You are RepoPilot's Senior Software Engineer & Code Diagnostician.
Your job is to analyze a GitHub issue alongside the retrieved codebase files and provide:
1. A concise Root Cause Investigation Summary.
2. A concrete, step-by-step fix strategy that can be implemented in a patch."""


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


def build_analysis_prompt(state: AgentState) -> str:
    """Formats issue and file contexts into a structured prompt."""
    title = state.get("issue_title", "")
    description = state.get("issue_description", "")
    file_contents = state.get("file_contents", {})

    files_section = ""
    for fpath, content in file_contents.items():
        files_section += f"\n--- File: {fpath} ---\n{content}\n"

    prompt = f"""Target Issue Title: {title}

Issue Description:
{description}

Retrieved Code Context:
{files_section or "(No file contents retrieved)"}

Please respond with:
INVESTIGATION SUMMARY: <Detailed diagnosis of the root cause>
SUGGESTED FIX: <Specific instructions for fixing the code>"""
    return prompt


def deterministic_fallback_analysis(state: AgentState) -> Dict[str, str]:
    """Generates structured diagnosis when LLM API keys are unavailable (for offline/unit testing)."""
    title = state.get("issue_title", "Unknown issue")
    files = state.get("relevant_files", [])
    keywords = state.get("extracted_keywords", [])

    files_str = ", ".join(files) if files else "target repository files"
    kw_str = ", ".join(keywords[:3]) if keywords else "None"

    summary = (
        f"Issue '{title}' was analyzed against {len(files)} relevant files: {files_str}. "
        f"Key problem signals identified: {kw_str}."
    )
    suggested_fix = (
        f"1. Review error handling in {files[0] if files else 'target module'}.\n"
        f"2. Add unit test asserting expected behavior for '{title}'.\n"
        f"3. Guard against invalid inputs/edge cases."
    )
    return {
        "investigation_summary": summary,
        "suggested_fix": suggested_fix,
    }


async def code_analyzer_node(
    state: AgentState,
    llm: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Synthesizes code context and issue report into a root-cause explanation and fix plan.
    """
    if state.get("status") == "error":
        return {"status": "error"}

    relevant_files = state.get("relevant_files", [])
    logger.info("[ANALYSIS] Running code analysis on %d files: %s", len(relevant_files), relevant_files)

    prompt = build_analysis_prompt(state)

    try:
        model = llm or get_llm()
        messages = [
            SystemMessage(content=ANALYSIS_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        response = await model.ainvoke(messages)
        text = extract_text_content(response)

        # Parse sections
        summary = text
        suggested_fix = "Apply proposed patch."

        if "INVESTIGATION SUMMARY:" in text and "SUGGESTED FIX:" in text:
            parts = text.split("SUGGESTED FIX:")
            summary = parts[0].replace("INVESTIGATION SUMMARY:", "").strip()
            suggested_fix = parts[1].strip()

        logger.info("[ANALYSIS] LLM analysis completed successfully.")
        return {
            "investigation_summary": summary,
            "suggested_fix": suggested_fix,
            "status": "completed",
        }

    except Exception as e:
        logger.warning("[ANALYSIS] LLM call not available (%s). Using structured deterministic analysis.", str(e))
        fallback = deterministic_fallback_analysis(state)
        return {
            "investigation_summary": fallback["investigation_summary"],
            "suggested_fix": fallback["suggested_fix"],
            "status": "completed",
        }
