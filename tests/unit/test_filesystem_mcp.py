"""
Unit tests for the Custom Filesystem MCP Server and Path Security.
"""

import pytest
from pathlib import Path
from repopilot.mcp.filesystem_server import (
    create_filesystem_mcp_server,
    resolve_safe_path,
    PathSecurityError,
)


@pytest.fixture
def test_workspace(tmp_path: Path) -> Path:
    """
    Creates a temporary workspace with sample repository structure:
    /workspace
      ├── src/
      │   ├── main.py
      │   └── utils.py
      ├── tests/
      │   └── test_main.py
      ├── README.md
      └── .secret_hidden
    """
    ws = tmp_path / "repo"
    ws.mkdir()

    src_dir = ws / "src"
    src_dir.mkdir()
    (src_dir / "main.py").write_text(
        "def calculate_total(items):\n    # TODO: fix division\n    return sum(items)\n",
        encoding="utf-8",
    )
    (src_dir / "utils.py").write_text(
        "def format_currency(value):\n    return f'${value:.2f}'\n",
        encoding="utf-8",
    )

    tests_dir = ws / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_main.py").write_text(
        "def test_calc():\n    assert calculate_total([1, 2]) == 3\n",
        encoding="utf-8",
    )

    (ws / "README.md").write_text(
        "# Test Repo\nSample repository for testing MCP filesystem tools.\n",
        encoding="utf-8",
    )

    (ws / ".secret_hidden").write_text("hidden key", encoding="utf-8")

    return ws


def get_tool_result(res) -> dict:
    """Helper to extract structured tool result payload from MCP response."""
    if hasattr(res, "structured_content") and isinstance(res.structured_content, dict):
        if "result" in res.structured_content:
            return res.structured_content["result"]
        return res.structured_content
    return {}


# ==============================================================================
# Security Tests: Path Traversal & Sandboxing
# ==============================================================================

def test_resolve_safe_path_valid(test_workspace: Path):
    """Safe paths within workspace resolve properly."""
    resolved = resolve_safe_path(test_workspace, "src/main.py")
    assert resolved == (test_workspace / "src" / "main.py").resolve()

    resolved_root = resolve_safe_path(test_workspace, "")
    assert resolved_root == test_workspace.resolve()


def test_resolve_safe_path_blocks_traversal(test_workspace: Path):
    """Path traversal sequences (../../) must raise PathSecurityError."""
    with pytest.raises(PathSecurityError):
        resolve_safe_path(test_workspace, "../../secret.txt")

    with pytest.raises(PathSecurityError):
        resolve_safe_path(test_workspace, "../")

    with pytest.raises(PathSecurityError):
        resolve_safe_path(test_workspace, "src/../../outside.txt")


# ==============================================================================
# Tool 1: list_files Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_list_files(test_workspace: Path):
    """Test listing repository files and subdirectories."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("list_files", {"subpath": ""})
    data = get_tool_result(res)

    assert "entries" in data
    paths = [e["path"] for e in data["entries"]]
    assert "src/main.py" in paths
    assert "src/utils.py" in paths
    assert "tests/test_main.py" in paths
    assert "README.md" in paths
    # Hidden files excluded by default
    assert ".secret_hidden" not in paths


@pytest.mark.asyncio
async def test_list_files_subpath(test_workspace: Path):
    """Test listing files within a specific subpath."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("list_files", {"subpath": "src"})
    data = get_tool_result(res)

    assert data["subpath"] == "src"
    paths = [e["path"] for e in data["entries"]]
    assert "src/main.py" in paths
    assert "tests/test_main.py" not in paths


@pytest.mark.asyncio
async def test_list_files_security_traversal(test_workspace: Path):
    """Test that list_files safely catches traversal attempts without crashing."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("list_files", {"subpath": "../../../"})
    data = get_tool_result(res)

    assert "error" in data
    assert "Security Violation" in data["error"]


# ==============================================================================
# Tool 2: read_file Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_read_file_full(test_workspace: Path):
    """Test reading an entire file."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("read_file", {"file_path": "src/main.py"})
    data = get_tool_result(res)

    assert data["file_path"] == "src/main.py"
    assert "def calculate_total" in data["content"]
    assert data["total_lines"] == 3


@pytest.mark.asyncio
async def test_read_file_line_range(test_workspace: Path):
    """Test slicing specific lines from a file."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("read_file", {
        "file_path": "src/main.py",
        "start_line": 2,
        "end_line": 2,
    })
    data = get_tool_result(res)

    assert "# TODO: fix division" in data["content"]
    assert "def calculate_total" not in data["content"]


@pytest.mark.asyncio
async def test_read_file_not_found(test_workspace: Path):
    """Test reading non-existent file returns clear error."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("read_file", {"file_path": "src/non_existent.py"})
    data = get_tool_result(res)

    assert "error" in data
    assert "File not found" in data["error"]


@pytest.mark.asyncio
async def test_read_file_security_traversal(test_workspace: Path):
    """Test that read_file blocks path traversal."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("read_file", {"file_path": "../../secret.txt"})
    data = get_tool_result(res)

    assert "error" in data
    assert "Security Violation" in data["error"]


# ==============================================================================
# Tool 3: search_files Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_search_files_found(test_workspace: Path):
    """Test searching for a pattern across repo files."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("search_files", {"pattern": "calculate_total"})
    data = get_tool_result(res)

    assert data["total_matches"] >= 2  # Found in main.py and test_main.py
    files_with_matches = {m["file_path"] for m in data["matches"]}
    assert "src/main.py" in files_with_matches
    assert "tests/test_main.py" in files_with_matches


@pytest.mark.asyncio
async def test_search_files_case_sensitivity(test_workspace: Path):
    """Test case-sensitive vs case-insensitive search."""
    server = create_filesystem_mcp_server(test_workspace)
    
    # Case-insensitive should match "Sample repository" or "sample"
    res_lower = await server.call_tool("search_files", {"pattern": "sample", "case_sensitive": False})
    data_lower = get_tool_result(res_lower)
    assert data_lower["total_matches"] > 0

    # Case-sensitive searching uppercase
    res_upper = await server.call_tool("search_files", {"pattern": "SAMPLE", "case_sensitive": True})
    data_upper = get_tool_result(res_upper)
    assert data_upper["total_matches"] == 0


@pytest.mark.asyncio
async def test_search_files_security_traversal(test_workspace: Path):
    """Test that search_files blocks traversal in subpath."""
    server = create_filesystem_mcp_server(test_workspace)
    res = await server.call_tool("search_files", {"pattern": "password", "subpath": "../.."})
    data = get_tool_result(res)

    assert "error" in data
    assert "Security Violation" in data["error"]


# ==============================================================================
# MCP Protocol & Tools Registration Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_mcp_tools_registered(test_workspace: Path):
    """Verify all 3 tools are exposed via the MCP protocol."""
    server = create_filesystem_mcp_server(test_workspace)
    tools = await server.list_tools()
    tool_names = {t.name for t in tools}

    assert "list_files" in tool_names
    assert "read_file" in tool_names
    assert "search_files" in tool_names
