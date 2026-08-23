"""
Slack MCP Client Module.
Connects to the official prebuilt Slack MCP server (@modelcontextprotocol/server-slack)
via stdio transport and exposes notification and messaging tools.
"""

import os
import json
import logging
from typing import Any, Dict, List, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from repopilot.config import settings

logger = logging.getLogger("repopilot.mcp.slack")


class SlackMCPClient:
    """
    Client for interacting with the official prebuilt Slack MCP server over stdio.
    """

    def __init__(
        self,
        bot_token: Optional[str] = None,
        team_id: Optional[str] = None,
    ):
        self.bot_token = bot_token or settings.slack_bot_token
        self.team_id = team_id or settings.slack_team_id
        self._session: Optional[ClientSession] = None
        self._stdio_context = None
        self._read_stream = None
        self._write_stream = None
        self._available_tools: List[Dict[str, Any]] = []

    @property
    def is_configured(self) -> bool:
        """Returns True if required Slack authentication credentials are provided."""
        return bool(self.bot_token and self.team_id)

    @property
    def is_connected(self) -> bool:
        """Returns True if the client has an active MCP session."""
        return self._session is not None

    async def connect(self) -> None:
        """
        Launches the prebuilt Slack MCP server process via npx and establishes the session.
        """
        if self.is_connected:
            return

        if not self.is_configured:
            logger.info("Slack MCP credentials not configured; skipping Slack MCP connection.")
            return

        env = os.environ.copy()
        if self.bot_token:
            env["SLACK_BOT_TOKEN"] = self.bot_token
        if self.team_id:
            env["SLACK_TEAM_ID"] = self.team_id

        server_params = StdioServerParameters(
            command="npx",
            args=["-y", "@modelcontextprotocol/server-slack"],
            env=env,
        )

        logger.info("Connecting to prebuilt Slack MCP Server (@modelcontextprotocol/server-slack)...")

        try:
            self._stdio_context = stdio_client(server_params)
            self._read_stream, self._write_stream = await self._stdio_context.__aenter__()

            self._session = ClientSession(self._read_stream, self._write_stream)
            await self._session.__aenter__()

            # Initialize MCP session
            await self._session.initialize()

            # Discover available tools
            await self.discover_tools()
            logger.info("Connected to Slack MCP Server successfully.")

        except Exception as e:
            logger.warning("Notice: Slack MCP Server connection skipped or unavailable: %s", str(e))
            await self.disconnect()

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
        logger.info("Disconnected from Slack MCP Server.")

    async def __aenter__(self) -> "SlackMCPClient":
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.disconnect()

    async def list_tools(self) -> List[Any]:
        """Queries the Slack MCP server for raw Tool objects."""
        if not self._session:
            return []
        response = await self._session.list_tools()
        return response.tools

    async def discover_tools(self) -> List[Dict[str, Any]]:
        """Queries the Slack MCP server for available tools via tools/list."""
        if not self._session:
            return []

        response = await self._session.list_tools()
        self._available_tools = []

        for tool in response.tools:
            schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", {})
            self._available_tools.append({
                "name": tool.name,
                "description": tool.description,
                "input_schema": schema,
            })

        logger.info("Discovered %d tools from Slack MCP Server", len(self._available_tools))
        return self._available_tools

    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Any:
        """Executes a tool on the Slack MCP server and parses the response."""
        if not self._session:
            return {"error": "Slack MCP client is not connected.", "is_error": True}

        args = arguments or {}
        logger.info("Calling Slack MCP tool: %s with args %s", name, args)

        try:
            response = await self._session.call_tool(name, args)

            if getattr(response, "is_error", False):
                err_text = response.content[0].text if response.content else "Unknown Slack MCP error"
                return {"error": err_text, "is_error": True}

            if response.content:
                first_item = response.content[0]
                if hasattr(first_item, "text"):
                    try:
                        return json.loads(first_item.text)
                    except (json.JSONDecodeError, TypeError):
                        return {"text": first_item.text}

            return {}
        except Exception as e:
            logger.warning("Slack MCP tool call '%s' error: %s", name, str(e))
            return {"error": str(e), "is_error": True}

    async def post_message(self, channel_id: str, text: str) -> Dict[str, Any]:
        """Posts a message to a Slack channel via Slack MCP tool."""
        return await self.call_tool("slack_post_message", {"channel_id": channel_id, "text": text})

    async def reply_to_thread(self, channel_id: str, thread_ts: str, text: str) -> Dict[str, Any]:
        """Replies to a specific Slack message thread via Slack MCP tool."""
        return await self.call_tool("slack_reply_to_thread", {
            "channel_id": channel_id,
            "thread_ts": thread_ts,
            "text": text,
        })
