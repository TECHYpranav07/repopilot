"""
GitHub MCP Client Module.
Connects to the prebuilt GitHub MCP server (@modelcontextprotocol/server-github)
via stdio transport and exposes read and write GitHub operations.
"""

import os
import json
import logging
from typing import Any, Dict, List, Optional
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from repopilot.config import settings

logger = logging.getLogger("repopilot.mcp.github")


class GitHubMCPClient:
    """
    Client for interacting with the official prebuilt GitHub MCP server over stdio.
    """

    def __init__(self, github_token: Optional[str] = None):
        self.github_token = github_token or settings.github_personal_access_token
        self._session: Optional[ClientSession] = None
        self._stdio_context = None
        self._read_stream = None
        self._write_stream = None
        self._available_tools: List[Dict[str, Any]] = []

    @property
    def is_connected(self) -> bool:
        """Returns True if the client has an active MCP session."""
        return self._session is not None

    async def connect(self) -> None:
        """
        Launches the prebuilt GitHub MCP server process via npx and establishes the session.
        """
        if self.is_connected:
            return

        env = os.environ.copy()
        if self.github_token:
            env["GITHUB_PERSONAL_ACCESS_TOKEN"] = self.github_token

        server_params = StdioServerParameters(
            command="npx",
            args=["-y", "@modelcontextprotocol/server-github"],
            env=env,
        )

        logger.info("Connecting to prebuilt GitHub MCP Server (@modelcontextprotocol/server-github)...")

        try:
            self._stdio_context = stdio_client(server_params)
            self._read_stream, self._write_stream = await self._stdio_context.__aenter__()

            self._session = ClientSession(self._read_stream, self._write_stream)
            await self._session.__aenter__()

            # Initialize MCP session
            await self._session.initialize()

            # Discover available tools
            await self.discover_tools()
            logger.info("Connected to GitHub MCP Server successfully.")

        except Exception as e:
            logger.error("Failed to connect to GitHub MCP Server: %s", str(e))
            await self.disconnect()
            raise

    async def disconnect(self) -> None:
        """Closes the MCP session and cleans up process streams."""
        if self._session:
            try:
                await self._session.__aexit__(None, None, None)
            except Exception:
                pass
            self._session = None

        if self._stdio_context:
            try:
                await self._stdio_context.__aexit__(None, None, None)
            except Exception:
                pass
            self._stdio_context = None

        self._read_stream = None
        self._write_stream = None
        logger.info("Disconnected from GitHub MCP Server.")

    async def __aenter__(self) -> "GitHubMCPClient":
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.disconnect()

    async def list_tools(self) -> List[Any]:
        """
        Queries the GitHub MCP server for raw Tool objects.
        """
        if not self._session:
            raise RuntimeError("GitHub MCP client is not connected.")
        response = await self._session.list_tools()
        return response.tools

    async def discover_tools(self) -> List[Dict[str, Any]]:
        """
        Queries the GitHub MCP server for available tools via tools/list.
        """
        if not self._session:
            raise RuntimeError("GitHub MCP client is not connected.")

        response = await self._session.list_tools()
        self._available_tools = []

        for tool in response.tools:
            schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", {})
            self._available_tools.append({
                "name": tool.name,
                "description": tool.description,
                "input_schema": schema,
            })

        logger.info("Discovered %d tools from GitHub MCP Server", len(self._available_tools))
        return self._available_tools

    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Any:
        """
        Executes a tool on the GitHub MCP server and parses the response.
        """
        if not self._session:
            raise RuntimeError("GitHub MCP client is not connected. Call connect() or use 'async with'.")

        args = arguments or {}
        logger.info("Calling GitHub MCP tool: %s with args %s", name, args)

        try:
            response = await self._session.call_tool(name, args)

            # Check for error payload
            if getattr(response, "is_error", False):
                err_text = response.content[0].text if response.content else "Unknown GitHub MCP error"
                return {"error": err_text, "is_error": True}

            # Parse text content (GitHub MCP server serializes JSON into TextContent)
            if response.content:
                first_item = response.content[0]
                if hasattr(first_item, "text"):
                    try:
                        return json.loads(first_item.text)
                    except (json.JSONDecodeError, TypeError):
                        return {"text": first_item.text}

            return {}
        except Exception as e:
            logger.warning("GitHub MCP tool call '%s' error: %s", name, str(e))
            return {"error": str(e), "is_error": True}

    # --------------------------------------------------------------------------
    # Read-Oriented GitHub Tool Helpers
    # --------------------------------------------------------------------------

    async def get_issue(self, owner: str, repo: str, issue_number: int) -> Dict[str, Any]:
        """
        Retrieves details for a specific issue from GitHub.
        """
        return await self.call_tool(
            "get_issue",
            {"owner": owner, "repo": repo, "issue_number": issue_number},
        )

    async def list_issues(
        self,
        owner: str,
        repo: str,
        state: str = "open",
        per_page: int = 10,
    ) -> List[Dict[str, Any]] | Dict[str, Any]:
        """
        Lists issues in a repository.
        """
        return await self.call_tool(
            "list_issues",
            {"owner": owner, "repo": repo, "state": state, "per_page": per_page},
        )

    async def search_repositories(self, query: str, per_page: int = 10) -> Dict[str, Any]:
        """
        Searches repositories across GitHub.
        """
        return await self.call_tool("search_repositories", {"query": query, "per_page": per_page})

    async def get_file_contents(
        self,
        owner: str,
        repo: str,
        path: str,
        branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Reads file contents directly from GitHub.
        """
        args: Dict[str, Any] = {"owner": owner, "repo": repo, "path": path}
        if branch:
            args["branch"] = branch
        return await self.call_tool("get_file_contents", args)

    # --------------------------------------------------------------------------
    # Write-Oriented GitHub Tool Helpers
    # --------------------------------------------------------------------------

    async def create_pull_request(
        self,
        owner: str,
        repo: str,
        title: str,
        body: str,
        head: str,
        base: str = "main",
    ) -> Dict[str, Any]:
        """
        Creates a Pull Request on GitHub (Used only after explicit human approval).
        """
        return await self.call_tool(
            "create_pull_request",
            {
                "owner": owner,
                "repo": repo,
                "title": title,
                "body": body,
                "head": head,
                "base": base,
            },
        )
