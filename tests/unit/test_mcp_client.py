"""
Unit tests for FilesystemMCPClient connecting to Filesystem MCP Server over stdio.
"""

import pytest
from pathlib import Path
from repopilot.mcp.client import FilesystemMCPClient


@pytest.fixture
def mock_workspace(tmp_path: Path) -> Path:
    """Creates a temporary workspace for client integration tests."""
    ws = tmp_path / "client_test_repo"
    ws.mkdir()

    src_dir = ws / "src"
    src_dir.mkdir()
    (src_dir / "calc.py").write_text(
        "def add(a, b):\n    return a + b\n\ndef divide(a, b):\n    return a / b\n",
        encoding="utf-8",
    )

    (ws / "README.md").write_text("# Client Test Workspace\n", encoding="utf-8")
    return ws


@pytest.mark.asyncio
async def test_client_connect_and_disconnect(mock_workspace: Path):
    """Verify client can connect and cleanly disconnect from server."""
    client = FilesystemMCPClient(workspace_path=mock_workspace)
    assert not client.is_connected

    await client.connect()
    assert client.is_connected

    await client.disconnect()
    assert not client.is_connected


@pytest.mark.asyncio
async def test_client_async_context_manager(mock_workspace: Path):
    """Verify client works as an async context manager."""
    async with FilesystemMCPClient(workspace_path=mock_workspace) as client:
        assert client.is_connected
    assert not client.is_connected


@pytest.mark.asyncio
async def test_client_discover_tools(mock_workspace: Path):
    """Verify tool discovery returns list_files, read_file, search_files."""
    async with FilesystemMCPClient(workspace_path=mock_workspace) as client:
        tools = await client.list_tools()
        tool_names = [t.name for t in tools]

        assert "list_files" in tool_names
        assert "read_file" in tool_names
        assert "search_files" in tool_names


@pytest.mark.asyncio
async def test_client_call_list_files(mock_workspace: Path):
    """Verify list_files call through MCP client."""
    async with FilesystemMCPClient(workspace_path=mock_workspace) as client:
        res = await client.list_files(subpath="src")
        assert "entries" in res
        paths = [e["path"] for e in res["entries"]]
        assert "src/calc.py" in paths


@pytest.mark.asyncio
async def test_client_call_read_file(mock_workspace: Path):
    """Verify read_file call through MCP client."""
    async with FilesystemMCPClient(workspace_path=mock_workspace) as client:
        res = await client.read_file(file_path="src/calc.py", start_line=1, end_line=2)
        assert "content" in res
        assert "def add(a, b):" in res["content"]
        assert "def divide" not in res["content"]


@pytest.mark.asyncio
async def test_client_call_search_files(mock_workspace: Path):
    """Verify search_files call through MCP client."""
    async with FilesystemMCPClient(workspace_path=mock_workspace) as client:
        res = await client.search_files(pattern="def divide")
        assert res.get("total_matches", 0) >= 1
        matches = res.get("matches", [])
        assert matches[0]["file_path"] == "src/calc.py"
        assert "def divide(a, b):" in matches[0]["line_content"]


@pytest.mark.asyncio
async def test_client_security_traversal_rejected(mock_workspace: Path):
    """Verify that path traversal attempts via MCP client are safely rejected."""
    async with FilesystemMCPClient(workspace_path=mock_workspace) as client:
        res = await client.read_file(file_path="../../system_secret.txt")
        assert "error" in res
        assert "Security Violation" in res["error"]
