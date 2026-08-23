"""
Custom Filesystem MCP Server for RepoPilot.

Exposes secure repository inspection tools (list_files, read_file, search_files)
via the official Model Context Protocol (MCP) Python SDK.
"""

import os
import sys
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("repopilot.mcp.filesystem")


class PathSecurityError(PermissionError):
    """Raised when a path traversal attempt or unauthorized access is detected."""
    pass


def resolve_safe_path(workspace_root: Path | str, relative_path: str = "") -> Path:
    """
    Safely resolves a path relative to the workspace root and ensures it does not
    escape the designated workspace directory.

    Args:
        workspace_root: The root directory that boundaries all file operations.
        relative_path: The user-supplied or agent-supplied relative path.

    Returns:
        Path: The fully resolved, safe absolute Path.

    Raises:
        PathSecurityError: If the resolved path lies outside the workspace directory.
    """
    root = Path(workspace_root).resolve()
    
    # Strip any leading slashes/backslashes to treat it purely relative to root
    clean_subpath = relative_path.lstrip("/\\") if relative_path else ""
    target = (root / clean_subpath).resolve()

    # Verify that target is inside root using commonpath
    try:
        common = os.path.commonpath([str(root), str(target)])
        if os.path.abspath(common) != str(root):
            raise PathSecurityError(
                f"Security Violation: Access denied to path outside workspace: '{relative_path}'"
            )
    except ValueError:
        # On Windows, paths on different drives raise ValueError
        raise PathSecurityError(
            f"Security Violation: Access denied across drives: '{relative_path}'"
        )

    return target


def create_filesystem_mcp_server(workspace_root: str | Path) -> MCPServer:
    """
    Creates and configures the Filesystem MCPServer instance with registered tools.

    Args:
        workspace_root: Absolute or relative path to the allowed repository workspace.

    Returns:
        MCPServer: Configured MCP Server ready to serve stdio or direct tool calls.
    """
    root_path = Path(workspace_root).resolve()
    server = MCPServer("repopilot-filesystem")

    @server.tool()
    def list_files(
        subpath: str = "",
        max_depth: int = 3,
        include_hidden: bool = False,
    ) -> Dict[str, Any]:
        """
        Lists files and subdirectories inside the workspace up to max_depth.

        Args:
            subpath: Optional subdirectory path relative to the workspace root.
            max_depth: Maximum recursion depth (default: 3).
            include_hidden: Whether to include hidden files/directories starting with '.' (default: False).
        """
        logger.info("Tool called: list_files(subpath='%s', max_depth=%d)", subpath, max_depth)
        try:
            target_dir = resolve_safe_path(root_path, subpath)
            if not target_dir.exists():
                return {"error": f"Directory not found: '{subpath}'", "entries": []}
            if not target_dir.is_dir():
                return {"error": f"Path is not a directory: '{subpath}'", "entries": []}

            entries: List[Dict[str, Any]] = []

            for root, dirs, files in os.walk(target_dir):
                rel_root = Path(root).relative_to(target_dir)
                depth = len(rel_root.parts)

                if not include_hidden:
                    # Filter out hidden directories in-place
                    dirs[:] = [d for d in dirs if not d.startswith(".")]

                if depth >= max_depth:
                    dirs.clear()  # Stop descending further
                    continue

                for d in dirs:
                    if not include_hidden and d.startswith("."):
                        continue
                    item_path = (Path(root) / d).relative_to(root_path)
                    entries.append({
                        "name": d,
                        "path": str(item_path).replace("\\", "/"),
                        "type": "directory",
                    })

                for f in files:
                    if not include_hidden and f.startswith("."):
                        continue
                    file_full_path = Path(root) / f
                    item_path = file_full_path.relative_to(root_path)
                    entries.append({
                        "name": f,
                        "path": str(item_path).replace("\\", "/"),
                        "type": "file",
                        "size_bytes": file_full_path.stat().st_size if file_full_path.exists() else 0,
                    })

            return {
                "workspace_root": str(root_path),
                "subpath": subpath,
                "total_entries": len(entries),
                "entries": entries,
            }

        except PathSecurityError as e:
            logger.warning("Security alert in list_files: %s", str(e))
            return {"error": str(e), "entries": []}
        except Exception as e:
            logger.error("Error in list_files: %s", str(e), exc_info=True)
            return {"error": f"Failed to list files: {str(e)}", "entries": []}

    @server.tool()
    def read_file(
        file_path: str,
        start_line: Optional[int] = None,
        end_line: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Reads the content of a specific file inside the workspace.

        Args:
            file_path: Relative path to the file inside the workspace.
            start_line: Optional 1-based start line index (inclusive).
            end_line: Optional 1-based end line index (inclusive).
        """
        logger.info("Tool called: read_file(file_path='%s', start=%s, end=%s)", file_path, start_line, end_line)
        try:
            target_file = resolve_safe_path(root_path, file_path)
            
            if not target_file.exists():
                return {"error": f"File not found: '{file_path}'", "content": None}
            if not target_file.is_file():
                return {"error": f"Path is not a regular file: '{file_path}'", "content": None}

            # Read text with utf-8 encoding and fallback replacement
            with open(target_file, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()

            total_lines = len(lines)
            
            # 1-indexed line slicing
            s_idx = max(1, start_line) - 1 if start_line is not None else 0
            e_idx = min(total_lines, end_line) if end_line is not None else total_lines

            if s_idx >= total_lines or (start_line is not None and start_line > total_lines):
                selected_content = ""
            else:
                selected_content = "".join(lines[s_idx:e_idx])

            return {
                "file_path": file_path.replace("\\", "/"),
                "total_lines": total_lines,
                "start_line": s_idx + 1 if total_lines > 0 else 0,
                "end_line": e_idx,
                "content": selected_content,
            }

        except PathSecurityError as e:
            logger.warning("Security alert in read_file: %s", str(e))
            return {"error": str(e), "content": None}
        except Exception as e:
            logger.error("Error in read_file: %s", str(e), exc_info=True)
            return {"error": f"Failed to read file: {str(e)}", "content": None}

    @server.tool()
    def search_files(
        pattern: str,
        subpath: str = "",
        case_sensitive: bool = False,
        max_results: int = 50,
    ) -> Dict[str, Any]:
        """
        Searches for a text pattern across repository files within the workspace.

        Args:
            pattern: String text to search for across files.
            subpath: Optional subdirectory path to limit search scope.
            case_sensitive: Whether the text match should be case-sensitive (default: False).
            max_results: Maximum number of match occurrences to return (default: 50).
        """
        logger.info("Tool called: search_files(pattern='%s', subpath='%s')", pattern, subpath)
        if not pattern:
            return {"error": "Search pattern cannot be empty.", "matches": []}

        try:
            target_dir = resolve_safe_path(root_path, subpath)
            if not target_dir.exists() or not target_dir.is_dir():
                return {"error": f"Search directory not found: '{subpath}'", "matches": []}

            matches: List[Dict[str, Any]] = []
            query = pattern if case_sensitive else pattern.lower()

            for root, dirs, files in os.walk(target_dir):
                # Ignore hidden directories like .git
                dirs[:] = [d for d in dirs if not d.startswith(".")]

                for file_name in files:
                    if file_name.startswith("."):
                        continue

                    full_path = Path(root) / file_name
                    rel_path = str(full_path.relative_to(root_path)).replace("\\", "/")

                    try:
                        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                            for line_num, line in enumerate(f, start=1):
                                check_line = line if case_sensitive else line.lower()
                                if query in check_line:
                                    matches.append({
                                        "file_path": rel_path,
                                        "line_number": line_num,
                                        "line_content": line.rstrip("\r\n"),
                                    })
                                    if len(matches) >= max_results:
                                        return {
                                            "pattern": pattern,
                                            "total_matches": len(matches),
                                            "matches": matches,
                                            "truncated": True,
                                        }
                    except Exception:
                        # Skip unreadable or binary files
                        continue

            return {
                "pattern": pattern,
                "total_matches": len(matches),
                "matches": matches,
                "truncated": False,
            }

        except PathSecurityError as e:
            logger.warning("Security alert in search_files: %s", str(e))
            return {"error": str(e), "matches": []}
        except Exception as e:
            logger.error("Error in search_files: %s", str(e), exc_info=True)
            return {"error": f"Failed to search files: {str(e)}", "matches": []}

    return server


if __name__ == "__main__":
    import asyncio
    import argparse

    parser = argparse.ArgumentParser(description="RepoPilot Filesystem MCP Server")
    parser.add_argument(
        "--workspace",
        type=str,
        default=os.environ.get("WORKSPACE_DIR", "./workspaces"),
        help="Root path to the repository workspace",
    )
    args = parser.parse_args()

    workspace = Path(args.workspace).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    logger.info("Starting Filesystem MCP Server on workspace: %s", workspace)

    server_instance = create_filesystem_mcp_server(workspace)
    asyncio.run(server_instance.run_stdio_async())
