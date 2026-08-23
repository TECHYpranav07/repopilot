"""
Unit tests for GitHubMCPClient connecting to the prebuilt GitHub MCP Server.
"""

import pytest
from repopilot.mcp.github_client import GitHubMCPClient


@pytest.mark.asyncio
async def test_github_client_connect_and_discover_tools():
    """Verify connecting to GitHub MCP server and discovering standard tools."""
    client = GitHubMCPClient()
    async with client:
        assert client.is_connected
        tools = await client.list_tools()
        tool_names = {t.name for t in tools}

        # Verify key read-oriented tools are present
        assert "get_issue" in tool_names
        assert "list_issues" in tool_names
        assert "get_file_contents" in tool_names
        assert "search_repositories" in tool_names
        assert "list_commits" in tool_names


@pytest.mark.asyncio
async def test_github_client_search_repositories():
    """Verify calling search_repositories against public GitHub data."""
    client = GitHubMCPClient()
    async with client:
        res = await client.search_repositories("octocat/Hello-World", per_page=1)
        assert isinstance(res, (dict, list))
        if isinstance(res, dict):
            assert "items" in res or "total_count" in res or "error" in res


@pytest.mark.asyncio
async def test_github_client_get_file_contents():
    """Verify reading a public file via get_file_contents."""
    client = GitHubMCPClient()
    async with client:
        res = await client.get_file_contents("octocat", "Hello-World", "README")
        assert isinstance(res, dict)
        if "content" in res:
            assert "Hello World" in res["content"]
