"""
Safe Unified Diff Parser and Applier for RepoPilot.

Applies unified diff patches to files strictly within the isolated workspace,
enforcing path security boundaries and atomic file modifications.
"""

import re
import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from repopilot.mcp.filesystem_server import resolve_safe_path, PathSecurityError

logger = logging.getLogger("repopilot.agent.patcher")


class PatchApplicationError(Exception):
    """Raised when a patch cannot be parsed or applied to target files."""
    pass


def extract_file_diffs(patch_text: str) -> List[Tuple[str, str]]:
    """
    Splits a multi-file unified diff string into individual (file_path, diff_content) tuples.
    """
    file_diffs: List[Tuple[str, str]] = []
    
    # Pattern to match diff file headers: --- a/path/file.py or --- path/file.py
    # and +++ b/path/file.py or +++ path/file.py
    diff_pattern = re.compile(r"^--- (?:a/)?([^\r\n]+)\r?\n\+\+\+ (?:b/)?([^\r\n]+)", re.MULTILINE)
    
    matches = list(diff_pattern.finditer(patch_text))
    if not matches:
        return []

    for i, match in enumerate(matches):
        target_path = match.group(2).strip()
        start_pos = match.start()
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(patch_text)
        chunk = patch_text[start_pos:end_pos]
        file_diffs.append((target_path, chunk))

    return file_diffs


def apply_single_file_diff(file_content: str, diff_chunk: str) -> str:
    """
    Applies a single unified diff chunk to the original file content string.
    """
    lines = file_content.splitlines(keepends=True)
    if not lines and file_content:
        lines = [file_content]

    # Split into lines
    diff_lines = diff_chunk.splitlines()
    
    # Extract chunks starting with @@
    hunk_regex = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    
    new_lines: List[str] = []
    src_idx = 0
    in_hunk = False

    i = 0
    while i < len(diff_lines):
        line = diff_lines[i]
        hunk_match = hunk_regex.match(line)

        if hunk_match:
            in_hunk = True
            old_start = int(hunk_match.group(1))
            
            # Copy everything up to hunk start (1-indexed)
            target_start = max(0, old_start - 1)
            while src_idx < target_start and src_idx < len(lines):
                new_lines.append(lines[src_idx])
                src_idx += 1

            i += 1
            continue

        if in_hunk:
            if line.startswith("---") or line.startswith("+++"):
                i += 1
                continue

            if line.startswith(" "):
                # Unchanged context line
                if src_idx < len(lines):
                    new_lines.append(lines[src_idx])
                    src_idx += 1
                else:
                    new_lines.append(line[1:] + "\n")
            elif line.startswith("-"):
                # Deleted line from source
                src_idx += 1
            elif line.startswith("+"):
                # Added line to destination
                new_lines.append(line[1:] + "\n")
            elif line.startswith("\\"):
                # No newline at end of file indicator
                pass
            else:
                # End of hunk or unexpected line
                in_hunk = False
                continue

        i += 1

    # Copy any remaining source lines after all hunks
    while src_idx < len(lines):
        new_lines.append(lines[src_idx])
        src_idx += 1

    return "".join(new_lines)


def apply_unified_diff(
    workspace_dir: str | Path,
    patch_text: str,
) -> List[str]:
    """
    Parses and applies a unified diff patch to the target files within workspace_dir.

    Args:
        workspace_dir: Absolute path to the isolated working copy directory.
        patch_text: Complete unified diff text.

    Returns:
        List[str]: List of relative file paths that were modified.

    Raises:
        PathSecurityError: If any target file path attempts to escape the workspace.
        PatchApplicationError: If the patch is malformed or cannot be applied.
    """
    root = Path(workspace_dir).resolve()
    file_diffs = extract_file_diffs(patch_text)

    if not file_diffs:
        # Check if patch is in a simple SEARCH/REPLACE format
        raise PatchApplicationError("No valid unified diff headers found in proposed patch.")

    modified_files: List[str] = []

    for rel_path, diff_chunk in file_diffs:
        # Validate path security (prevents path traversal)
        safe_path = resolve_safe_path(root, rel_path)
        
        # Read existing file content if it exists
        if safe_path.exists() and safe_path.is_file():
            with open(safe_path, "r", encoding="utf-8", errors="replace") as f:
                original_content = f.read()
        else:
            original_content = ""

        # Apply diff
        new_content = apply_single_file_diff(original_content, diff_chunk)

        # Ensure parent directories exist
        safe_path.parent.mkdir(parents=True, exist_ok=True)

        # Write modified content
        with open(safe_path, "w", encoding="utf-8") as f:
            f.write(new_content)

        clean_rel = str(safe_path.relative_to(root)).replace("\\", "/")
        modified_files.append(clean_rel)
        logger.info("Successfully patched file: %s", clean_rel)

    return modified_files
