"""
Model Context Protocol (MCP) tool integration layer for RepoPilot.
"""

from .filesystem_server import (
    create_filesystem_mcp_server,
    resolve_safe_path,
    PathSecurityError,
)
from .github_client import GitHubMCPClient
from .client import FilesystemMCPClient, RepoPilotMCPClient, MCPClient, UnifiedMCPClient

__all__ = [
    "create_filesystem_mcp_server",
    "resolve_safe_path",
    "PathSecurityError",
    "FilesystemMCPClient",
    "GitHubMCPClient",
    "RepoPilotMCPClient",
    "MCPClient",
    "UnifiedMCPClient",
]
