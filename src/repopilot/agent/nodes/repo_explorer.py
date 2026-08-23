"""
Node: Repository Explorer
Role: Discovers relevant codebase files using Filesystem MCP search and read tools.
"""

import logging
from typing import Any, Dict, List, Optional
from repopilot.agent.state import AgentState
from repopilot.mcp.client import RepoPilotMCPClient

logger = logging.getLogger("repopilot.agent.repo_explorer")


async def repo_explorer_node(
    state: AgentState,
    mcp_client: Optional[RepoPilotMCPClient] = None,
) -> Dict[str, Any]:
    """
    Searches and reads relevant code files in the repository using the Filesystem MCP server.
    """
    if state.get("status") == "error":
        return {"status": "error"}

    keywords = state.get("extracted_keywords", [])
    logger.info("[EXPLORATION] Exploring repository with keywords: %s", keywords)

    relevant_files: List[str] = []
    file_contents: Dict[str, str] = {}

    if mcp_client and mcp_client.filesystem.is_connected:
        # Search for each extracted keyword
        for kw in keywords[:5]:  # Limit to top 5 keywords
            logger.info("[EXPLORATION] Searching workspace for keyword: '%s'", kw)
            search_res = await mcp_client.filesystem.search_files(pattern=kw, max_results=10)
            if isinstance(search_res, dict) and "matches" in search_res:
                for match in search_res["matches"]:
                    f_path = match["file_path"]
                    if f_path not in relevant_files and not f_path.startswith("tests/"):
                        relevant_files.append(f_path)

        # Fallback: if no files matched keywords, list top-level repository files
        if not relevant_files:
            logger.info("[EXPLORATION] No files matched keywords directly. Listing workspace files...")
            list_res = await mcp_client.filesystem.list_files(max_depth=2)
            if isinstance(list_res, dict) and "entries" in list_res:
                for entry in list_res["entries"]:
                    if entry.get("type") == "file" and entry.get("path", "").endswith(".py"):
                        relevant_files.append(entry["path"])
                    if len(relevant_files) >= 3:
                        break

        # Read contents of relevant files
        for rel_file in relevant_files[:5]:
            logger.info("[EXPLORATION] Reading file content via Filesystem MCP: %s", rel_file)
            read_res = await mcp_client.filesystem.read_file(file_path=rel_file)
            if isinstance(read_res, dict) and "content" in read_res:
                file_contents[rel_file] = read_res["content"]

    logger.info("[EXPLORATION] Found %d relevant files: %s", len(relevant_files), relevant_files)

    return {
        "relevant_files": relevant_files,
        "file_contents": file_contents,
        "status": "repo_explored",
    }
