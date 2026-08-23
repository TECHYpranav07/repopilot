"""
Unit tests for RepoPilotMCPClient orchestrating both Filesystem and GitHub MCP servers.
"""

import pytest
from pathlib import Path
from repopilot.mcp.client import RepoPilotMCPClient


@pytest.fixture
def mock_workspace(tmp_path: Path) -> Path:
    """Creates a temporary workspace."""
    ws = tmp_path / "unified_repo"
    ws.mkdir()
    (ws / "hello.py").write_text("print('hello')", encoding="utf-8")
    return ws


@pytest.mark.asyncio
async def test_unified_client_lifecycle(mock_workspace: Path):
    """Verify unified client manages lifecycle of both servers concurrently."""
    client = RepoPilotMCPClient(workspace_path=mock_workspace)
    assert not client.filesystem.is_connected
    assert not client.github.is_connected

    async with client:
        assert client.filesystem.is_connected
        assert client.github.is_connected

        # Local filesystem call
        fs_res = await client.filesystem.list_files()
        assert "entries" in fs_res

        # GitHub remote call
        gh_tools = await client.github.list_tools()
        assert len(gh_tools) > 0

    assert not client.filesystem.is_connected
    assert not client.github.is_connected
