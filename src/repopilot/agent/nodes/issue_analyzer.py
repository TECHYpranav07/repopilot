"""
Node: Issue Analyzer
Role: Fetches issue details via GitHub MCP and extracts code symbols and error clues.
"""

import re
import logging
from typing import Any, Dict, List, Optional
from repopilot.agent.state import AgentState
from repopilot.mcp.client import RepoPilotMCPClient

logger = logging.getLogger("repopilot.agent.issue_analyzer")


def extract_keywords_from_text(text: str) -> List[str]:
    """Extracts code identifiers, function calls, exception names, and file names from issue text."""
    if not text:
        return []

    keywords = set()

    # 1. Matches text in backticks: `calculate_total`, `calc.py`
    backtick_matches = re.findall(r"`([^`\n]+)`", text)
    for m in backtick_matches:
        cleaned = m.strip("()")
        if cleaned:
            keywords.add(cleaned)

    # 2. Matches Python function call patterns: calculate_total()
    func_matches = re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(\)", text)
    for m in func_matches:
        keywords.add(m)

    # 3. Matches Python file names: src/calc.py or math_utils.py
    file_matches = re.findall(r"\b([a-zA-Z0-9_\-/\\]+\.py)\b", text)
    for m in file_matches:
        keywords.add(m.replace("\\", "/"))

    # 4. Matches Common Python Exceptions: ZeroDivisionError, ValueError, KeyError
    exception_matches = re.findall(r"\b([A-Z][a-zA-Z0-9]*(?:Error|Exception|Warning))\b", text)
    for m in exception_matches:
        keywords.add(m)

    # Filter out empty or trivial words
    stop_words = {"None", "True", "False", "Exception", "Error"}
    filtered = [k for k in sorted(keywords) if k not in stop_words and len(k) > 1]
    return filtered


async def issue_analyzer_node(
    state: AgentState,
    mcp_client: Optional[RepoPilotMCPClient] = None,
) -> Dict[str, Any]:
    """
    Analyzes the issue specified in AgentState using GitHub MCP.
    """
    repo = state.get("repository", "")
    issue_number = state.get("issue_number", 0)

    logger.info("[ISSUE] Starting analysis for issue %s#%s", repo, issue_number)

    owner = state.get("repo_owner")
    name = state.get("repo_name")

    if not owner or not name:
        if "/" in repo:
            owner, name = repo.split("/", 1)
        else:
            owner, name = "unknown", repo

    issue_data = {}

    if mcp_client and mcp_client.github.is_connected:
        logger.info("[ISSUE] Fetching issue details via GitHub MCP: %s/%s#%s", owner, name, issue_number)
        issue_data = await mcp_client.github.get_issue(owner=owner, repo=name, issue_number=issue_number)

    if issue_data.get("is_error") or "error" in issue_data:
        err_msg = issue_data.get("error", f"Failed to retrieve issue #{issue_number}")
        # If caller provided fallback title/description in state, use it with a warning
        if state.get("issue_title") or state.get("issue_description"):
            logger.warning("[ISSUE] Remote GitHub issue fetch notice: %s. Using provided issue context.", err_msg)
        else:
            logger.error("[ISSUE] Error retrieving issue: %s", err_msg)
            return {
                "status": "error",
                "errors": [f"GitHub MCP Error: {err_msg}"],
            }

    title = issue_data.get("title") or state.get("issue_title") or f"Issue #{issue_number}"
    body = issue_data.get("body") or state.get("issue_description") or ""

    full_text = f"{title}\n{body}"
    keywords = extract_keywords_from_text(full_text)

    logger.info("[ISSUE] Retrieved issue title: '%s'", title)
    logger.info("[ISSUE] Extracted %d keywords: %s", len(keywords), keywords)

    return {
        "repo_owner": owner,
        "repo_name": name,
        "issue_title": title,
        "issue_description": body,
        "extracted_keywords": keywords,
        "status": "issue_analyzed",
    }
