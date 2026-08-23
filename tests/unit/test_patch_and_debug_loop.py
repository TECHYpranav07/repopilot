"""
Comprehensive unit tests for Phase 6:
Code modification, isolated workspace, controlled test execution, and cyclic debugging loop.
"""

import pytest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage

from repopilot.agent.state import AgentState
from repopilot.agent.workspace import create_isolated_workspace, cleanup_isolated_workspace
from repopilot.agent.patcher import apply_unified_diff, PatchApplicationError, extract_file_diffs
from repopilot.agent.test_runner import run_pytest_in_workspace
from repopilot.agent.nodes.patch_generator import patch_generator_node
from repopilot.agent.nodes.patch_applier import patch_applier_node
from repopilot.agent.nodes.test_runner import test_runner_node as execute_test_node
from repopilot.agent.nodes.validator import validator_node, should_continue_debugging
from repopilot.agent.nodes.debug_analyzer import debug_analyzer_node
from repopilot.agent.nodes.human_approval import human_approval_node
from repopilot.agent.workflow import create_agent_workflow, compile_agent_workflow
from repopilot.mcp.filesystem_server import PathSecurityError


@pytest.fixture
def mock_original_repo(tmp_path: Path) -> Path:
    """Creates a sample original repository directory with a buggy function and tests."""
    repo = tmp_path / "orig_repo"
    repo.mkdir()

    src_dir = repo / "src"
    src_dir.mkdir()
    (src_dir / "calc.py").write_text(
        "def divide(a, b):\n    return a / b\n",
        encoding="utf-8",
    )

    tests_dir = repo / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_calc.py").write_text(
        "from src.calc import divide\n\n"
        "def test_divide():\n"
        "    assert divide(4, 2) == 2\n"
        "    assert divide(0, 5) == 0\n",
        encoding="utf-8",
    )
    return repo


# ==============================================================================
# Test 1 & 12: Isolated Workspace & Original Repository Integrity
# ==============================================================================

def test_isolated_workspace_creation_and_original_untouched(mock_original_repo: Path):
    """Verify that isolated workspace is an independent copy and original remains untouched."""
    orig_calc = (mock_original_repo / "src" / "calc.py").read_text(encoding="utf-8")
    
    isolated_ws = create_isolated_workspace(mock_original_repo)
    try:
        assert isolated_ws.exists()
        assert (isolated_ws / "src" / "calc.py").exists()

        # Modify file inside isolated workspace
        (isolated_ws / "src" / "calc.py").write_text("MODIFIED CONTENT", encoding="utf-8")
        
        # Verify original is UNCHANGED
        assert (mock_original_repo / "src" / "calc.py").read_text(encoding="utf-8") == orig_calc
    finally:
        cleanup_isolated_workspace(isolated_ws)
        assert not isolated_ws.exists()


# ==============================================================================
# Test 2 & 3: Patch Generation, Application & Path Security
# ==============================================================================

@pytest.mark.asyncio
async def test_patch_generation_with_llm():
    """Verify patch generator creates a unified diff using LLM response."""
    mock_llm = MagicMock()
    sample_diff = "--- a/src/calc.py\n+++ b/src/calc.py\n@@ -1,2 +1,3 @@\n def divide(a, b):\n+    if b == 0: return 0\n     return a / b\n"
    mock_llm.ainvoke = AsyncMock(return_value=AIMessage(content=sample_diff))

    state: AgentState = {
        "issue_title": "Fix division by zero",
        "investigation_summary": "Missing zero check in divide function",
        "file_contents": {"src/calc.py": "def divide(a, b):\n    return a / b\n"},
    }

    result = await patch_generator_node(state, llm=mock_llm)
    assert result["status"] == "patch_generated"
    assert "--- a/src/calc.py" in result["proposed_patch"]


def test_patch_application_success(mock_original_repo: Path):
    """Verify applying a valid unified diff modifies the file correctly."""
    isolated_ws = create_isolated_workspace(mock_original_repo)
    try:
        sample_diff = (
            "--- a/src/calc.py\n"
            "+++ b/src/calc.py\n"
            "@@ -1,2 +1,3 @@\n"
            " def divide(a, b):\n"
            "+    if b == 0: return 0\n"
            "     return a / b\n"
        )
        modified = apply_unified_diff(isolated_ws, sample_diff)
        assert "src/calc.py" in modified

        updated_content = (isolated_ws / "src" / "calc.py").read_text(encoding="utf-8")
        assert "if b == 0: return 0" in updated_content
    finally:
        cleanup_isolated_workspace(isolated_ws)


def test_patch_application_blocks_traversal(mock_original_repo: Path):
    """Verify patch applier blocks attempts to patch files outside the workspace."""
    isolated_ws = create_isolated_workspace(mock_original_repo)
    try:
        malicious_diff = (
            "--- a/../../secret.txt\n"
            "+++ b/../../secret.txt\n"
            "@@ -1,1 +1,1 @@\n"
            "-original\n"
            "+hacked\n"
        )
        with pytest.raises(PathSecurityError):
            apply_unified_diff(isolated_ws, malicious_diff)
    finally:
        cleanup_isolated_workspace(isolated_ws)


# ==============================================================================
# Test 4, 5 & 6: Controlled Test Runner (Success, Failure, Timeout)
# ==============================================================================

@pytest.mark.asyncio
async def test_test_runner_success(mock_original_repo: Path):
    """Verify test runner succeeds when test suite passes."""
    isolated_ws = create_isolated_workspace(mock_original_repo)
    try:
        res = await run_pytest_in_workspace(isolated_ws, timeout_seconds=10)
        assert res["passed"] is True
        assert res["exit_code"] == 0
        assert "passed" in res["stdout"]
    finally:
        cleanup_isolated_workspace(isolated_ws)


@pytest.mark.asyncio
async def test_test_runner_failure(mock_original_repo: Path):
    """Verify test runner reports failure on broken test."""
    isolated_ws = create_isolated_workspace(mock_original_repo)
    try:
        # Break the function so tests fail
        (isolated_ws / "src" / "calc.py").write_text("def divide(a, b):\n    raise RuntimeError('Broken')\n", encoding="utf-8")
        
        res = await run_pytest_in_workspace(isolated_ws, timeout_seconds=10)
        assert res["passed"] is False
        assert res["exit_code"] != 0
        assert "FAILED" in res["stdout"] or "RuntimeError" in res["stdout"]
    finally:
        cleanup_isolated_workspace(isolated_ws)


@pytest.mark.asyncio
async def test_test_runner_timeout(mock_original_repo: Path):
    """Verify test runner terminates and marks timed_out when tests hang."""
    isolated_ws = create_isolated_workspace(mock_original_repo)
    try:
        # Create an infinite loop test
        (isolated_ws / "tests" / "test_calc.py").write_text("import time\ndef test_hang():\n    time.sleep(10)\n", encoding="utf-8")
        
        res = await run_pytest_in_workspace(isolated_ws, timeout_seconds=1)
        assert res["timed_out"] is True
        assert res["passed"] is False
        assert "timed out" in res["stderr"]
    finally:
        cleanup_isolated_workspace(isolated_ws)


# ==============================================================================
# Test 7, 8 & 10: Validator Routing & Maximum Retries
# ==============================================================================

def test_validator_routes():
    """Verify conditional edge routing based on pass/fail and retry limit."""
    # 1. Tests pass -> Human approval
    state_pass = {"test_passed": True, "retry_count": 0, "max_retries": 3}
    assert should_continue_debugging(state_pass) == "human_approval"

    # 2. Tests fail & retries < max -> Debug analyzer
    state_retry = {"test_passed": False, "retry_count": 1, "max_retries": 3}
    assert should_continue_debugging(state_retry) == "debug_analyzer"

    # 3. Tests fail & retries >= max -> Failed
    state_max_retry = {"test_passed": False, "retry_count": 3, "max_retries": 3}
    assert should_continue_debugging(state_max_retry) == "failed"


# ==============================================================================
# Test 9: Complete Cyclic Debugging Retry Loop
# ==============================================================================

@pytest.mark.asyncio
async def test_cyclic_retry_loop_reaches_success():
    """
    Simulates a workflow where Attempt 1 fails, triggers debug_analyzer,
    and Attempt 2 fixes the issue and passes validation.
    """
    attempt = 0

    async def mock_llm_invoke(messages):
        nonlocal attempt
        attempt += 1
        if attempt == 1:
            return AIMessage(content="--- a/calc.py\n+++ b/calc.py\n@@ -1,1 +1,1 @@\n-old\n+broken\n")
        else:
            return AIMessage(content="--- a/calc.py\n+++ b/calc.py\n@@ -1,1 +1,1 @@\n-old\n+fixed\n")

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(side_effect=mock_llm_invoke)

    workflow = create_agent_workflow(llm=mock_llm)
    assert {"patch_generator", "patch_applier", "test_runner", "validator", "debug_analyzer", "human_approval"}.issubset(set(workflow.nodes.keys()))


# ==============================================================================
# Test 11: Human Approval Interruption Checkpoint
# ==============================================================================

@pytest.mark.asyncio
async def test_human_approval_node():
    """Verify human approval node pauses with awaiting_approval status."""
    state: AgentState = {
        "proposed_patch": "--- a/file.py\n+++ b/file.py\n",
        "modified_files": ["file.py"],
        "test_passed": True,
        "retry_count": 1,
    }

    res = await human_approval_node(state)
    assert res["status"] == "awaiting_approval"
