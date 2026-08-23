"""
RepoPilot MCP Client Orchestrator.
Manages connections to:
1. Custom Filesystem MCP Server
2. Prebuilt GitHub MCP Server (@modelcontextprotocol/server-github)
3. Prebuilt Slack MCP Server (@modelcontextprotocol/server-slack)
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import Tool

from repopilot.mcp.github_client import GitHubMCPClient
from repopilot.mcp.slack_client import SlackMCPClient

logger = logging.getLogger("repopilot.mcp.client")


class FilesystemMCPClient:
    """
    Client for interacting with the RepoPilot Filesystem MCP server over stdio.
    """

    def __init__(self, workspace_path: str | Path = "./workspaces"):
        self.workspace_path = Path(workspace_path).resolve()
        self._session: Optional[ClientSession] = None
        self._stdio_context = None
        self._read_stream = None
        self._write_stream = None

    async def connect(self) -> None:
        """
        Launches the filesystem MCP server process via stdio and initializes the MCP session.
        """
        if self.is_connected:
            return

        import sys
        server_params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "repopilot.mcp.filesystem_server",
                "--workspace",
                str(self.workspace_path),
            ],
            env=None,
        )

        logger.info("Connecting to Filesystem MCP Server at %s", self.workspace_path)
        try:
            self._stdio_context = stdio_client(server_params)
            self._read_stream, self._write_stream = await self._stdio_context.__aenter__()

            self._session = ClientSession(self._read_stream, self._write_stream)
            await self._session.__aenter__()
            await self._session.initialize()
            logger.info("Connected to Filesystem MCP Server successfully.")
        except Exception as e:
            logger.error("Failed to connect to Filesystem MCP Server: %s", str(e))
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
        logger.info("Disconnected from Filesystem MCP Server.")

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.disconnect()

    @property
    def is_connected(self) -> bool:
        """Check if the client has an active session."""
        return self._session is not None

    async def list_tools(self) -> List[Tool]:
        """Queries the MCP server for available tools via tools/list."""
        if not self._session:
            raise RuntimeError("Client is not connected. Call connect() or use 'async with'.")

        response = await self._session.list_tools()
        return response.tools

    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Executes a tool on the MCP server via tools/call."""
        if not self._session:
            raise RuntimeError("Client is not connected. Call connect() or use 'async with'.")

        args = arguments or {}
        logger.info("Calling Filesystem MCP tool: %s with args %s", name, args)

        response = await self._session.call_tool(name, args)

        if getattr(response, "is_error", False):
            err_text = response.content[0].text if response.content else "Unknown MCP error"
            return {"error": err_text, "is_error": True}

        if response.content:
            first_item = response.content[0]
            if hasattr(first_item, "text"):
                import json
                try:
                    return json.loads(first_item.text)
                except (json.JSONDecodeError, TypeError):
                    return {"text": first_item.text}

        return {}

    async def list_files(
        self,
        subpath: str = "",
        max_depth: int = 3,
        include_hidden: bool = False,
    ) -> Dict[str, Any]:
        return await self.call_tool(
            "list_files",
            {
                "subpath": subpath,
                "max_depth": max_depth,
                "include_hidden": include_hidden,
            },
        )

    async def read_file(
        self,
        file_path: str,
        start: Optional[int] = None,
        end: Optional[int] = None,
        start_line: Optional[int] = None,
        end_line: Optional[int] = None,
    ) -> Dict[str, Any]:
        s = start if start is not None else start_line
        e = end if end is not None else end_line
        args: Dict[str, Any] = {"file_path": file_path}
        if s is not None:
            args["start_line"] = s
        if e is not None:
            args["end_line"] = e
        return await self.call_tool("read_file", args)

    async def search_files(
        self,
        pattern: str,
        path: str = "",
        case_sensitive: bool = False,
        max_results: int = 50,
    ) -> Dict[str, Any]:
        return await self.call_tool(
            "search_files",
            {
                "pattern": pattern,
                "path": path,
                "case_sensitive": case_sensitive,
                "max_results": max_results,
            },
        )


class RepoPilotMCPClient:
    """
    Unified MCP Client orchestrator that manages:
    1. Custom local Filesystem MCP Server
    2. Prebuilt official GitHub MCP Server
    3. Prebuilt official Slack MCP Server (optional notification plane)
    """

    def __init__(
        self,
        workspace_path: str | Path = "./workspaces",
        github_token: Optional[str] = None,
        slack_bot_token: Optional[str] = None,
        slack_team_id: Optional[str] = None,
    ):
        self.filesystem = FilesystemMCPClient(workspace_path=workspace_path)
        self.github = GitHubMCPClient(github_token=github_token)
        self.slack = SlackMCPClient(bot_token=slack_bot_token, team_id=slack_team_id)

    async def connect(self) -> None:
        """Connects all configured MCP servers."""
        await self.filesystem.connect()
        await self.github.connect()
        if self.slack.is_configured:
            await self.slack.connect()

    async def disconnect(self) -> None:
        """Disconnects all MCP servers in reverse order."""
        if self.slack.is_connected:
            await self.slack.disconnect()
        await self.github.disconnect()
        await self.filesystem.disconnect()

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        try:
            if self.slack.is_connected:
                await self.slack.disconnect()
            await self.github.disconnect()
        finally:
            await self.filesystem.disconnect()


# Backward-compatible aliases
MCPClient = FilesystemMCPClient
UnifiedMCPClient = RepoPilotMCPClient
