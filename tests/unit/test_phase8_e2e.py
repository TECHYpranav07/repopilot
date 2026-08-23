"""
Phase 8 End-to-End Validation Test Suite for RepoPilot.

Validates:
1. Complete End-to-End Happy Path (Issue -> Patch -> Test Pass -> Human Approval -> PR).
2. Live Cyclic Retry Loop (Attempt 1 Fails -> Debug Analysis -> Attempt 2 Passes).
3. Max Retries Exhaustion Guard (No Infinite Loops).
4. Human Rejection Gate (Zero Git / GitHub Write Operations).
5. Error Diagnostics & Safe Degradation.
"""

import pytest
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage

from repopilot.agent.state import AgentState
from repopilot.agent.workspace import create_isolated_workspace, cleanup_isolated_workspace
from repopilot.agent.workflow import create_agent_workflow, compile_agent_workflow
from repopilot.agent.git_manager import GitSecurityError


@pytest.fixture
def e2e_sample_repo(tmp_path: Path) -> Path:
    """Sets up a real local repository with a divide-by-zero bug and a pytest test."""
    repo = tmp_path / "e2e_calc_repo"
    repo.mkdir()

    src = repo / "src"
    src.mkdir()
    (src / "calc.py").write_text(
        "def divide(a, b):\n    return a / b\n",
        encoding="utf-8",
    )

    tests = repo / "tests"
    tests.mkdir()
    (tests / "test_calc.py").write_text(
        "from src.calc import divide\n\n"
        "def test_divide_valid():\n"
        "    assert divide(10, 2) == 5\n"
        "    assert divide(0, 4) == 0\n\n"
        "def test_divide_by_zero():\n"
        "    assert divide(5, 0) == 0\n",
        encoding="utf-8",
    )
    return repo


# ==============================================================================
# Part 2: Complete End-to-End Workflow (Happy Path)
# ==============================================================================

@pytest.mark.asyncio
async def test_e2e_full_workflow_happy_path(e2e_sample_repo: Path):
    """
    Executes the entire 14-node workflow from issue intake to Pull Request creation.
    """
    isolated_ws = create_isolated_workspace(e2e_sample_repo)

    try:
        mock_mcp = MagicMock()
        mock_mcp.github.is_connected = True
        mock_mcp.github.get_issue = AsyncMock(return_value={
            "title": "Handle division by zero in divide()",
            "body": "When b is 0, divide(a, b) crashes with ZeroDivisionError. It should return 0.",
        })
        mock_mcp.filesystem.is_connected = True
        mock_mcp.filesystem.search_files = AsyncMock(return_value={
            "matches": [{"file_path": "src/calc.py", "line_number": 1, "line_content": "def divide"}]
        })
        mock_mcp.filesystem.list_files = AsyncMock(return_value={
            "entries": [{"type": "file", "path": "src/calc.py"}]
        })
        mock_mcp.filesystem.read_file = AsyncMock(return_value={
            "file_path": "src/calc.py",
            "content": "def divide(a, b):\n    return a / b\n",
        })
        mock_mcp.github.call_tool = AsyncMock(return_value={
            "html_url": "https://github.com/test-org/calc-service/pull/42",
            "number": 42,
        })

        correct_patch = (
            "--- a/src/calc.py\n"
            "+++ b/src/calc.py\n"
            "@@ -1,2 +1,3 @@\n"
            " def divide(a, b):\n"
            "+    if b == 0: return 0\n"
            "     return a / b\n"
        )
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=AIMessage(content=correct_patch))

        workflow = create_agent_workflow(mcp_client=mock_mcp, llm=mock_llm)
        app = workflow.compile()

        state: AgentState = {
            "repository": "test-org/calc-service",
            "repo_owner": "test-org",
            "repo_name": "calc-service",
            "issue_number": 10,
            "original_workspace_path": str(e2e_sample_repo),
            "isolated_workspace_path": str(isolated_ws),
            "retry_count": 0,
            "max_retries": 3,
            "human_approved": True,       # Explicit human approval granted
            "approval_status": "approved",
            "status": "initialized",
            "modified_files": [],
        }

        final_state = await app.ainvoke(state)

        # 1. Verification of Workflow Progression
        assert final_state["status"] == "pr_created"
        assert final_state["test_passed"] is True
        assert final_state["test_exit_code"] == 0
        assert final_state["retry_count"] == 0
        assert "src/calc.py" in final_state["modified_files"]

        # 2. Verification of Git & PR Metadata
        assert final_state["branch_name"].startswith("repopilot/fix-10-")
        assert "Handle division by zero" in final_state["commit_message"]
        assert final_state["push_status"] == "pushed"
        assert final_state["pr_url"] == "https://github.com/test-org/calc-service/pull/42"
        assert final_state["pr_number"] == 42
        assert "## Problem" in final_state["pr_body"]
        assert "## Validation" in final_state["pr_body"]

        # 3. Verification of Original Repo Safety (untouched)
        original_code = (e2e_sample_repo / "src" / "calc.py").read_text(encoding="utf-8")
        assert "if b == 0" not in original_code

    finally:
        cleanup_isolated_workspace(isolated_ws)


# ==============================================================================
# Part 3: Real Cyclic Retry Path (Attempt 1 Fails -> Debug Analysis -> Attempt 2 Passes)
# ==============================================================================

@pytest.mark.asyncio
async def test_e2e_retry_loop_recovers_after_failure(e2e_sample_repo: Path):
    """
    Demonstrates that:
    - Attempt 1 generates a broken patch.
    - Pytest fails inside the sandbox.
    - Debug Analyzer diagnoses the traceback.
    - Attempt 2 generates the corrected patch.
    - Pytest passes and routes to human approval.
    """
    isolated_ws = create_isolated_workspace(e2e_sample_repo)

    try:
        mock_mcp = MagicMock()
        mock_mcp.github.is_connected = True
        mock_mcp.github.get_issue = AsyncMock(return_value={
            "title": "Fix `divide()` crash",
            "body": "Zero division bug in `src/calc.py`.",
        })
        mock_mcp.filesystem.is_connected = True
        mock_mcp.filesystem.search_files = AsyncMock(return_value={
            "matches": [{"file_path": "src/calc.py", "line_number": 1, "line_content": "def divide"}]
        })
        mock_mcp.filesystem.list_files = AsyncMock(return_value={
            "entries": [{"type": "file", "path": "src/calc.py"}]
        })
        mock_mcp.filesystem.read_file = AsyncMock(return_value={
            "file_path": "src/calc.py",
            "content": "def divide(a, b):\n    return a / b\n",
        })
        mock_mcp.github.call_tool = AsyncMock(return_value={"html_url": "https://github.com/org/repo/pull/1", "number": 1})

        # LLM returns broken patch on attempt 1, correct patch on attempt 2
        def multi_attempt_llm(messages):
            for m in messages:
                content = m.content if hasattr(m, "content") else str(m)
                if "PREVIOUS ATTEMPT FAILED" in content:
                    # Second patch attempt (incorporating debug analysis)
                    return AIMessage(content=(
                        "--- a/src/calc.py\n"
                        "+++ b/src/calc.py\n"
                        "@@ -1,2 +1,3 @@\n"
                        " def divide(a, b):\n"
                        "+    if b == 0: return 0\n"
                        "     return a / b\n"
                    ))
                elif "Root-Cause Debugger" in str(messages[0].content):
                    return AIMessage(content="The previous patch broke division by returning None. Return 0 instead.")

            # Attempt 1: bad patch that raises an exception
            return AIMessage(content=(
                "--- a/src/calc.py\n"
                "+++ b/src/calc.py\n"
                "@@ -1,2 +1,3 @@\n"
                " def divide(a, b):\n"
                "+    raise ValueError('Broken')\n"
                "     return a / b\n"
            ))

        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(side_effect=multi_attempt_llm)

        workflow = create_agent_workflow(mcp_client=mock_mcp, llm=mock_llm)
        app = workflow.compile()

        state: AgentState = {
            "repository": "test-org/calc-service",
            "repo_owner": "test-org",
            "repo_name": "calc-service",
            "issue_number": 20,
            "original_workspace_path": str(e2e_sample_repo),
            "isolated_workspace_path": str(isolated_ws),
            "retry_count": 0,
            "max_retries": 3,
            "human_approved": True,
            "approval_status": "approved",
            "status": "initialized",
            "modified_files": [],
        }

        final_state = await app.ainvoke(state)

        # Verified retry occurred
        assert final_state["retry_count"] == 1  # 1 retry was needed
        assert final_state["test_passed"] is True
        assert final_state["status"] == "pr_created"
        assert "debug_analysis" in final_state
        assert final_state["debug_analysis"] != ""

    finally:
        cleanup_isolated_workspace(isolated_ws)


# ==============================================================================
# Part 3: Max Retries Prevents Infinite Loops
# ==============================================================================

@pytest.mark.asyncio
async def test_e2e_max_retries_stops_workflow(e2e_sample_repo: Path):
    """
    Verifies that if patches continuously fail tests, the workflow halts
    when retry_count reaches max_retries without looping infinitely.
    """
    isolated_ws = create_isolated_workspace(e2e_sample_repo)

    try:
        mock_mcp = MagicMock()
        mock_mcp.github.is_connected = True
        mock_mcp.github.get_issue = AsyncMock(return_value={"title": "Bug", "body": "Details"})
        mock_mcp.filesystem.is_connected = True
        mock_mcp.filesystem.search_files = AsyncMock(return_value={"matches": []})
        mock_mcp.filesystem.list_files = AsyncMock(return_value={"entries": []})
        mock_mcp.filesystem.read_file = AsyncMock(return_value={"content": "def divide(a, b): return a / b"})

        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=AIMessage(content=(
            "--- a/src/calc.py\n"
            "+++ b/src/calc.py\n"
            "@@ -1,2 +1,3 @@\n"
            " def divide(a, b):\n"
            "+    raise RuntimeError('Always fails')\n"
            "     return a / b\n"
        )))

        workflow = create_agent_workflow(mcp_client=mock_mcp, llm=mock_llm)
        app = workflow.compile()

        state: AgentState = {
            "repository": "test-org/calc-service",
            "issue_number": 30,
            "original_workspace_path": str(e2e_sample_repo),
            "isolated_workspace_path": str(isolated_ws),
            "retry_count": 0,
            "max_retries": 3,
            "human_approved": True,
            "status": "initialized",
            "modified_files": [],
        }

        final_state = await app.ainvoke(state)

        # Loop must stop cleanly at max_retries
        assert final_state["retry_count"] == 3
        assert final_state["test_passed"] is False
        assert final_state["status"] == "validated"
        assert "pr_url" not in final_state

    finally:
        cleanup_isolated_workspace(isolated_ws)


# ==============================================================================
# Part 4: Human Approval REJECT Halts with Zero Git Changes
# ==============================================================================

@pytest.mark.asyncio
async def test_e2e_human_rejection_halts_cleanly(e2e_sample_repo: Path):
    """
    Verifies that when tests pass but the human reviewer issues REJECT:
    - The workflow stops immediately.
    - No branch is created.
    - No commit is made.
    - No push occurs.
    - No PR is opened.
    """
    isolated_ws = create_isolated_workspace(e2e_sample_repo)

    try:
        mock_mcp = MagicMock()
        mock_mcp.github.is_connected = True
        mock_mcp.github.get_issue = AsyncMock(return_value={"title": "Fix", "body": "Desc"})
        mock_mcp.filesystem.is_connected = True
        mock_mcp.filesystem.search_files = AsyncMock(return_value={"matches": []})
        mock_mcp.filesystem.list_files = AsyncMock(return_value={"entries": []})
        mock_mcp.filesystem.read_file = AsyncMock(return_value={"content": "def divide(a, b): return a / b"})

        correct_patch = (
            "--- a/src/calc.py\n"
            "+++ b/src/calc.py\n"
            "@@ -1,2 +1,3 @@\n"
            " def divide(a, b):\n"
            "+    if b == 0: return 0\n"
            "     return a / b\n"
        )
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=AIMessage(content=correct_patch))

        workflow = create_agent_workflow(mcp_client=mock_mcp, llm=mock_llm)
        app = workflow.compile()

        state: AgentState = {
            "repository": "test-org/calc-service",
            "issue_number": 40,
            "original_workspace_path": str(e2e_sample_repo),
            "isolated_workspace_path": str(isolated_ws),
            "retry_count": 0,
            "max_retries": 3,
            "human_approved": False,        # Explicitly REJECTED
            "approval_status": "rejected",
            "status": "initialized",
            "modified_files": [],
        }

        final_state = await app.ainvoke(state)

        # Verified halted at rejection gate
        assert final_state["status"] == "rejected"
        assert final_state["human_approved"] is False
        assert final_state["approval_status"] == "rejected"
        assert "branch_name" not in final_state
        assert "commit_sha" not in final_state
        assert "push_status" not in final_state
        assert "pr_url" not in final_state

    finally:
        cleanup_isolated_workspace(isolated_ws)


# ==============================================================================
# Part 7: Error Diagnostics on Invalid GitHub Issue
# ==============================================================================

@pytest.mark.asyncio
async def test_e2e_invalid_github_issue_fails_safely():
    """
    Verifies that when GitHub MCP returns an issue not found error,
    the workflow logs clean diagnostics and fails safely.
    """
    mock_mcp = MagicMock()
    mock_mcp.github.is_connected = True
    mock_mcp.github.get_issue = AsyncMock(return_value={"is_error": True, "error": "Not Found (404)"})

    workflow = create_agent_workflow(mcp_client=mock_mcp)
    app = workflow.compile()

    state: AgentState = {
        "repository": "nonexistent/repo",
        "issue_number": 99999,
        "status": "initialized",
        "errors": [],
    }

    final_state = await app.ainvoke(state)
    assert final_state["status"] == "error"
    assert len(final_state["errors"]) >= 1
    assert "Not Found" in final_state["errors"][0]
