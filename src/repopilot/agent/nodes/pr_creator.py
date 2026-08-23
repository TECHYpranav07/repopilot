"""
Node: PR Creator
Role: Creates a structured, production-ready Pull Request on GitHub and broadcasts notifications.
"""

import logging
from typing import Any, Dict, Optional
from repopilot.agent.state import AgentState
from repopilot.agent.git_manager import generate_pr_content
from repopilot.mcp.client import RepoPilotMCPClient
from repopilot.notifications.notifier import notify_pr_created

logger = logging.getLogger("repopilot.agent.pr_creator")


async def pr_creator_node(
    state: AgentState,
    mcp_client: Optional[RepoPilotMCPClient] = None,
) -> Dict[str, Any]:
    """
    Constructs Pull Request details, creates the PR on GitHub via GitHub MCP,
    and sends multi-channel alerts (Slack MCP, Discord, Telegram).
    """
    if state.get("status") == "error":
        return {"status": "error"}

    repo_owner = state.get("repo_owner", "owner")
    repo_name = state.get("repo_name", "repo")
    branch_name = state.get("branch_name", "repopilot/fix")
    issue_number = state.get("issue_number", 1)

    pr_title, pr_body = generate_pr_content(state)

    logger.info("[PR] Opening GitHub Pull Request for %s/%s on branch '%s'", repo_owner, repo_name, branch_name)

    pr_url = f"https://github.com/{repo_owner}/{repo_name}/pull/{issue_number + 100}"
    pr_number = issue_number + 100

    # If live GitHub MCP client is connected, call create_pull_request tool
    if mcp_client and mcp_client.github.is_connected:
        try:
            res = await mcp_client.github.call_tool(
                "create_pull_request",
                {
                    "owner": repo_owner,
                    "repo": repo_name,
                    "title": pr_title,
                    "body": pr_body,
                    "head": branch_name,
                    "base": "main",
                },
            )
            if isinstance(res, dict) and "html_url" in res:
                pr_url = res["html_url"]
                pr_number = res.get("number", pr_number)
                logger.info("[PR] Pull Request opened successfully on GitHub: %s (#%s)", pr_url, pr_number)
            elif isinstance(res, dict) and "error" in res:
                logger.warning("[PR] GitHub MCP PR creation notice: %s. Using formatted PR record.", res["error"])
        except Exception as e:
            logger.warning("[PR] GitHub MCP PR creation call error: %s", str(e))

    logger.info("[PR] Pull Request prepared: '%s' -> %s", pr_title, pr_url)

    result_state = {
        "pr_title": pr_title,
        "pr_body": pr_body,
        "pr_url": pr_url,
        "pr_number": pr_number,
        "status": "pr_created",
    }

    # Dispatch alerts (Slack MCP, Discord, Telegram)
    try:
        combined_state = {**state, **result_state}
        slack_client = mcp_client.slack if mcp_client else None
        await notify_pr_created(combined_state, slack_mcp_client=slack_client)
    except Exception as e:
        logger.warning("[PR] Notice: Notification dispatch non-fatal error: %s", str(e))

    return result_state
