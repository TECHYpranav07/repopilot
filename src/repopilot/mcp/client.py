"""
MCP Client implementation for RepoPilot.

Provides:
- FilesystemMCPClient: Client for the custom Filesystem MCP Server.
- RepoPilotMCPClient: Unified client orchestrating both Filesystem MCP and GitHub MCP.
"""

import sys
import os
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import Tool

from repopilot.mcp.github_client import GitHubMCPClient

logger = logging.getLogger("repopilot.mcp.client")


class FilesystemMCPClient:
    """
    Beginner-friendly MCP Client that manages a connection to the
    Filesystem MCP server over stdio.
    """

    def __init__(
        self,
        workspace_path: str | Path = "./workspaces",
        python_executable: Optional[str] = None,
    ):
        self.workspace_path = str(Path(workspace_path).resolve())
        self.python_executable = python_executable or sys.executable
        self._session: Optional[ClientSession] = None
        self._exit_stack = AsyncExitStack()

    async def connect(self) -> None:
        """
        Starts the Filesystem MCP Server subprocess and establishes the stdio session.
        """
        if self._session is not None:
            return  # Already connected

        env = os.environ.copy()
        current_pythonpath = env.get("PYTHONPATH", "")
        src_path = str(Path(__file__).resolve().parent.parent.parent)
        env["PYTHONPATH"] = f"{src_path}{os.pathsep}{current_pythonpath}" if current_pythonpath else src_path

        server_params = StdioServerParameters(
            command=self.python_executable,
            args=[
                "-m",
                "repopilot.mcp.filesystem_server",
                "--workspace",
                self.workspace_path,
            ],
            env=env,
        )

        logger.info("Connecting to Filesystem MCP Server at %s", self.workspace_path)

        read_stream, write_stream = await self._exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        session = await self._exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )
        await session.initialize()
        self._session = session
        logger.info("Connected to Filesystem MCP Server successfully.")

    async def disconnect(self) -> None:
        """
        Closes the MCP session and terminates the server subprocess.
        """
        if self._session is not None:
            await self._exit_stack.aclose()
            self._session = None
            self._exit_stack = AsyncExitStack()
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
        """
        Queries the MCP server for available tools via the `tools/list` protocol request.
        """
        if not self._session:
            raise RuntimeError("Client is not connected. Call connect() or use 'async with'.")

        response = await self._session.list_tools()
        return response.tools

    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Executes a tool on the MCP server via the `tools/call` protocol request.
        """
        if not self._session:
            raise RuntimeError("Client is not connected. Call connect() or use 'async with'.")

        args = arguments or {}
        logger.info("Calling Filesystem MCP tool: %s with args %s", name, args)

        response = await self._session.call_tool(name, args)

        if hasattr(response, "structured_content") and response.structured_content:
            if isinstance(response.structured_content, dict) and "result" in response.structured_content:
                return response.structured_content["result"]
            return response.structured_content

        if response.content:
            first_item = response.content[0]
            if hasattr(first_item, "text"):
                try:
                    return json.loads(first_item.text)
                except json.JSONDecodeError:
                    return {"text": first_item.text}

        return {}

    # --------------------------------------------------------------------------
    # Convenient Typed Helper Methods
    # --------------------------------------------------------------------------

    async def list_files(
        self,
        subpath: str = "",
        max_depth: int = 3,
        include_hidden: bool = False,
    ) -> Dict[str, Any]:
        """Convenience method to call `list_files`."""
        return await self.call_tool(
            "list_files",
            {"subpath": subpath, "max_depth": max_depth, "include_hidden": include_hidden},
        )

    async def read_file(
        self,
        file_path: str,
        start_line: Optional[int] = None,
        end_line: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Convenience method to call `read_file`."""
        args: Dict[str, Any] = {"file_path": file_path}
        if start_line is not None:
            args["start_line"] = start_line
        if end_line is not None:
            args["end_line"] = end_line
        return await self.call_tool("read_file", args)

    async def search_files(
        self,
        pattern: str,
        subpath: str = "",
        case_sensitive: bool = False,
        max_results: int = 50,
    ) -> Dict[str, Any]:
        """Convenience method to call `search_files`."""
        return await self.call_tool(
            "search_files",
            {
                "pattern": pattern,
                "subpath": subpath,
                "case_sensitive": case_sensitive,
                "max_results": max_results,
            },
        )


class RepoPilotMCPClient:
    """
    Unified MCP Client orchestrator that manages both:
    1. Custom local Filesystem MCP Server
    2. Prebuilt official GitHub MCP Server
    """

    def __init__(
        self,
        workspace_path: str | Path = "./workspaces",
        github_token: Optional[str] = None,
    ):
        self.filesystem = FilesystemMCPClient(workspace_path=workspace_path)
        self.github = GitHubMCPClient(github_token=github_token)

    async def connect(self) -> None:
        """Connects both Filesystem and GitHub MCP servers."""
        await self.filesystem.connect()
        await self.github.connect()

    async def disconnect(self) -> None:
        """Disconnects both MCP servers in reverse order."""
        await self.github.disconnect()
        await self.filesystem.disconnect()

    async def __aenter__(self):
        await self.filesystem.connect()
        await self.github.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # LIFO exit order: GitHub then Filesystem
        try:
            await self.github.disconnect()
        finally:
            await self.filesystem.disconnect()


# Backward-compatible aliases
MCPClient = FilesystemMCPClient
UnifiedMCPClient = RepoPilotMCPClient


if __name__ == "__main__":
    import asyncio

    async def demo():
        print("=" * 60)
        print("RepoPilot Unified MCP Client Demonstration")
        print("=" * 60)

        async with RepoPilotMCPClient(workspace_path=".") as client:
            print("\n1. Connected to BOTH Filesystem MCP & GitHub MCP Servers!")

            # Filesystem MCP Call
            print("\n2. [Filesystem MCP] Calling 'list_files'...")
            fs_res = await client.filesystem.list_files(subpath="src/repopilot", max_depth=1)
            print(f"   Found {fs_res.get('total_entries')} entries in src/repopilot")

            # GitHub MCP Call
            print("\n3. [GitHub MCP] Calling 'search_repositories'...")
            gh_res = await client.github.search_repositories("octocat/Hello-World", per_page=1)
            items = gh_res.get("items", []) if isinstance(gh_res, dict) else gh_res
            if items:
                print(f"   Found remote repo: {items[0].get('full_name')} ({items[0].get('html_url')})")

        print("\n" + "=" * 60)
        print("Unified MCP Client Closed Cleanly.")
        print("=" * 60)

    asyncio.run(demo())
