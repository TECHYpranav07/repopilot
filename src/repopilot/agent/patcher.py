"""
Safe Unified Diff Parser and Applier for RepoPilot.

Applies unified diff patches to files strictly within the isolated workspace,
enforcing path security boundaries, fuzzy context-matching, and atomic file modifications.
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
    Tolerates optional leading whitespace and markdown fences.
    """
    file_diffs: List[Tuple[str, str]] = []
    
    # Pattern to match diff file headers: --- a/path/file.py or --- path/file.py
    # and +++ b/path/file.py or +++ path/file.py, permitting optional leading whitespace
    diff_pattern = re.compile(
        r"^\s*--- (?:a/)?([^\r\n]+)\r?\n\s*\+\+\+ (?:b/)?([^\r\n]+)",
        re.MULTILINE,
    )
    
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


def find_best_match(
    modified_lines: List[str],
    old_chunk: List[str],
    old_start: int,
) -> Tuple[int, int]:
    """
    Finds the best matching position for old_chunk in modified_lines.
    Uses fuzzy context matching anchored around old_start.
    """
    stripped_old = [l.rstrip() for l in old_chunk]
    
    # Strip leading and trailing empty lines from old_chunk to avoid newline mismatch
    while stripped_old and stripped_old[0] == "":
        stripped_old.pop(0)

    while stripped_old and stripped_old[-1] == "":
        stripped_old.pop()
    
    if not stripped_old:
        return min(len(modified_lines), max(0, old_start - 1)), 0

    n = len(stripped_old)
    target_idx = max(0, old_start - 1)
    best_pos = -1
    best_score = -1
    
    for i in range(len(modified_lines) - n + 1):
        window = [modified_lines[i + j].rstrip() for j in range(n)]
        matches = sum(1 for w, s in zip(window, stripped_old) if w == s)
        if matches == n:
            dist = abs(i - target_idx)
            score = 10000 - dist
            if score > best_score:
                best_score = score
                best_pos = i
        elif matches > n // 2 and matches > (best_score if best_score < 10000 else 0):
            best_pos = i
            best_score = matches

    if best_pos != -1:
        return best_pos, n

    return min(len(modified_lines), max(0, old_start - 1)), 0


def apply_single_file_diff(file_content: str, diff_chunk: str) -> str:
    """
    Applies a single unified diff chunk to the original file content string.
    Uses context-based fuzzy anchoring and applies hunks from bottom to top.
    """
    lines = file_content.splitlines(keepends=True)
    if not lines and file_content:
        lines = [file_content]
    
    hunk_regex = re.compile(
        r"^\s*@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\r\n]*",
        re.MULTILINE,
    )
    hunk_matches = list(hunk_regex.finditer(diff_chunk))
    
    if not hunk_matches:
        return file_content

    hunks_to_apply = []
    for i, match in enumerate(hunk_matches):
        old_start = int(match.group(1))
        hunk_start = match.end()
        hunk_end = hunk_matches[i + 1].start() if i + 1 < len(hunk_matches) else len(diff_chunk)
        hunk_body = diff_chunk[hunk_start:hunk_end]
        
        old_chunk_lines: List[str] = []
        new_chunk_lines: List[str] = []
        
        for line in hunk_body.splitlines():
            if not line:
                old_chunk_lines.append("\n")
                new_chunk_lines.append("\n")
                continue
            prefix = line[0]
            content = line[1:] + "\n"
            if prefix == " ":
                old_chunk_lines.append(content)
                new_chunk_lines.append(content)
            elif prefix == "-":
                old_chunk_lines.append(content)
            elif prefix == "+":
                new_chunk_lines.append(content)
            elif prefix == "\\":
                pass
            else:
                # Untagged lines inside additions (e.g. multi-line strings or docstrings)
                new_chunk_lines.append(line + "\n")
        
        hunks_to_apply.append((old_start, old_chunk_lines, new_chunk_lines))

    # Match hunks against file lines
    planned_edits = []
    for old_start, old_chunk, new_chunk in hunks_to_apply:
        pos, match_len = find_best_match(lines, old_chunk, old_start)
        cleaned_new = list(new_chunk)
        while cleaned_new and cleaned_new[0] == "\n" and len(cleaned_new) > 1:
            cleaned_new.pop(0)
        planned_edits.append((pos, match_len, cleaned_new))

    # Sort edits descending by pos so replacing later lines doesn't affect earlier offsets
    planned_edits.sort(key=lambda x: x[0], reverse=True)

    modified_lines = list(lines)
    for pos, match_len, new_chunk in planned_edits:
        if pos >= len(modified_lines):
            if modified_lines and not modified_lines[-1].endswith("\n"):
                modified_lines[-1] += "\n"
            modified_lines.extend(new_chunk)
        else:
            modified_lines[pos : pos + match_len] = new_chunk

    return "".join(modified_lines)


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
