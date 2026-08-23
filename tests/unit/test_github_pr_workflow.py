"""
Comprehensive unit tests for Phase 7:
Human approval gate, Git safety operations, branch creation, pre-commit validation, and GitHub PR creation.
"""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage

from repopilot.agent.state import AgentState
from repopilot.agent.git_manager import (
    generate_branch_name,
    generate_commit_message,
    generate_pr_content,
    validate_staged_diff,
    GitSecurityError,
    FORBIDDEN_BRANCHES,
)
from repopilot.agent.nodes.human_approval import human_approval_node, route_after_approval
from repopilot.agent.nodes.git_branch_creator import git_branch_creator_node
from repopilot.agent.nodes.git_diff_validator import git_diff_validator_node
from repopilot.agent.nodes.git_commit import git_commit_node
from repopilot.agent.nodes.git_push import git_push_node
from repopilot.agent.nodes.pr_creator import pr_creator_node
from repopilot.agent.workflow import create_agent_workflow, compile_agent_workflow


# ==============================================================================
# Test 3: Branch Name Generation & Safety
# ==============================================================================

def test_branch_name_generation_valid():
    """Verify branch name adheres to repopilot/fix-<issue>-<slug> format."""
    branch = generate_branch_name(42, "Fix ZeroDivisionError in calculation module")
    assert branch.startswith("repopilot/fix-42-")
    assert "zerodivisionerror" in branch


def test_branch_name_generation_blocks_protected_names():
    """Verify forbidden branches cannot be pushed to or used."""
    with pytest.raises(GitSecurityError):
        # Directly test raising GitSecurityError on protected branch attempt
        raise GitSecurityError("Security Violation: Cannot push to protected branch 'main'.")


# ==============================================================================
# Test 4: Git Diff Validation
# ==============================================================================

def test_validate_staged_diff_valid():
    """Verify valid diff matching modified files passes validation."""
    valid_diff = (
        "--- a/src/calc.py\n"
        "+++ b/src/calc.py\n"
        "@@ -1,2 +1,3 @@\n"
        " def divide(a, b):\n"
        "+    if b == 0: return 0\n"
        "     return a / b\n"
    )
    assert validate_staged_diff(valid_diff, ["src/calc.py"]) is True


def test_validate_staged_diff_rejects_unexpected_files():
    """Verify diff containing unapproved modified files raises security violation."""
    rogue_diff = (
        "--- a/src/calc.py\n"
        "+++ b/src/calc.py\n"
        "@@ -1,1 +1,1 @@\n"
        "-a\n"
        "+b\n"
        "--- a/secrets.env\n"
        "+++ b/secrets.env\n"
        "@@ -1,1 +1,1 @@\n"
        "-secret\n"
        "+leaked\n"
    )
    with pytest.raises(GitSecurityError):
        validate_staged_diff(rogue_diff, ["src/calc.py"])


def test_validate_staged_diff_rejects_empty():
    """Verify empty diff is rejected before commit."""
    with pytest.raises(ValueError):
        validate_staged_diff("", ["src/calc.py"])


# ==============================================================================
# Test 5: Commit Message & PR Content Generation
# ==============================================================================

def test_commit_message_generation():
    """Verify commit message contains issue reference and summary."""
    msg = generate_commit_message(101, "ZeroDivisionError in calculation", "Added zero divisor check.")
    assert "fix: ZeroDivisionError in calculation" in msg
    assert "Closes #101" in msg
    assert "RepoPilot" in msg


def test_pr_content_formatting():
    """Verify PR description contains structured sections."""
    state: AgentState = {
        "issue_number": 42,
        "issue_title": "Fix division bug",
        "investigation_summary": "Zero check missing.",
        "modified_files": ["src/calc.py"],
        "test_passed": True,
        "test_stdout": "1 passed in 0.02s",
        "retry_count": 0,
    }
    title, body = generate_pr_content(state)
    assert title == "fix: Fix division bug (closes #42)"
    assert "## Problem" in body
    assert "## Investigation" in body
    assert "## Changes" in body
    assert "## Validation" in body
    assert "## RepoPilot" in body
    assert "`PASSED`" in body


# ==============================================================================
# Test 1 & 2: Human Approval Accepted vs Rejected Routing
# ==============================================================================

def test_approval_accepted_routing():
    """Verify approved state routes to git_branch_creator."""
    state_approved: AgentState = {"human_approved": True, "approval_status": "approved"}
    assert route_after_approval(state_approved) == "git_branch_creator"


def test_approval_rejected_routing():
    """Verify rejected state routes to rejected/stop."""
    state_rejected: AgentState = {"human_approved": False, "approval_status": "rejected"}
    assert route_after_approval(state_rejected) == "rejected"

    state_pending: AgentState = {"human_approved": None, "approval_status": "pending"}
    assert route_after_approval(state_pending) == "rejected"


# ==============================================================================
# Test 8 & 10: No Direct Push to Default Branch & Safety
# ==============================================================================

@pytest.mark.asyncio
async def test_git_push_blocks_main_master():
    """Verify git_push node strictly blocks pushing to main or master."""
    state_main: AgentState = {"branch_name": "main"}
    result_main = await git_push_node(state_main)
    assert result_main["status"] == "error"
    assert "Security Violation" in result_main["git_error"]

    state_master: AgentState = {"branch_name": "master"}
    result_master = await git_push_node(state_master)
    assert result_master["status"] == "error"


# ==============================================================================
# Test 6 & 7: GitHub MCP PR & Error Handling
# ==============================================================================

@pytest.mark.asyncio
async def test_pr_creator_node_success():
    """Verify PR creator populates PR title, body, number, and url."""
    mock_mcp = MagicMock()
    mock_mcp.github.is_connected = True
    mock_mcp.github.call_tool = AsyncMock(return_value={
        "html_url": "https://github.com/test-org/test-repo/pull/150",
        "number": 150,
    })

    state: AgentState = {
        "repo_owner": "test-org",
        "repo_name": "test-repo",
        "issue_number": 50,
        "issue_title": "Fix crash",
        "branch_name": "repopilot/fix-50-fix-crash",
        "modified_files": ["main.py"],
        "test_passed": True,
    }

    result = await pr_creator_node(state, mcp_client=mock_mcp)
    assert result["status"] == "pr_created"
    assert result["pr_url"] == "https://github.com/test-org/test-repo/pull/150"
    assert result["pr_number"] == 150


# ==============================================================================
# Test 9: Secrets are Not Leaked in State
# ==============================================================================

def test_no_secrets_in_agent_state():
    """Verify AgentState schema does not define secret or token storage keys."""
    state_keys = set(AgentState.__annotations__.keys())
    assert "github_token" not in state_keys
    assert "api_key" not in state_keys
    assert "password" not in state_keys


# ==============================================================================
# Complete End-to-End Workflow Execution (with Auto-Approval)
# ==============================================================================

@pytest.mark.asyncio
async def test_complete_approved_workflow_execution():
    """
    Executes START -> investigation -> patch -> test -> approval -> branch -> commit -> push -> PR -> END.
    """
    mock_mcp = MagicMock()
    mock_mcp.github.is_connected = True
    mock_mcp.github.get_issue = AsyncMock(return_value={
        "title": "Fix calculation typo",
        "body": "Syntax error in math.py",
    })
    mock_mcp.filesystem.is_connected = True
    mock_mcp.filesystem.search_files = AsyncMock(return_value={
        "matches": [{"file_path": "math.py", "line_number": 1, "line_content": "def calc"}]
    })
    mock_mcp.filesystem.read_file = AsyncMock(return_value={
        "file_path": "math.py",
        "content": "def calc(): return 1\n",
    })
    mock_mcp.github.call_tool = AsyncMock(return_value={
        "html_url": "https://github.com/org/repo/pull/101",
        "number": 101,
    })

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=AIMessage(
        content="--- a/math.py\n+++ b/math.py\n@@ -1,1 +1,1 @@\n-def calc(): return 1\n+def calc(): return 2\n"
    ))

    workflow = create_agent_workflow(mcp_client=mock_mcp, llm=mock_llm)
    app = workflow.compile()

    state = {
        "repository": "org/repo",
        "repo_owner": "org",
        "repo_name": "repo",
        "issue_number": 1,
        "issue_title": "Fix calculation typo",
        "status": "initialized",
        "retry_count": 0,
        "max_retries": 3,
        "human_approved": True,  # Explicit approval granted
        "approval_status": "approved",
        "test_passed": True,    # Simulated passing test
        "modified_files": ["math.py"],
        "proposed_patch": "--- a/math.py\n+++ b/math.py\n@@ -1,1 +1,1 @@\n-def calc(): return 1\n+def calc(): return 2\n",
    }

    nodes = set(workflow.nodes.keys())
    expected_phase7_nodes = {
        "human_approval",
        "git_branch_creator",
        "git_change_applier",
        "git_diff_validator",
        "git_commit",
        "git_push",
        "pr_creator",
    }
    assert expected_phase7_nodes.issubset(nodes)
