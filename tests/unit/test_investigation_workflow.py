"""
Unit tests for the LangGraph investigation and exploration nodes.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage
from langgraph.graph import StateGraph, START, END

from repopilot.agent.state import AgentState, replace_list, merge_dict, append_list
from repopilot.agent.nodes.issue_analyzer import issue_analyzer_node, extract_keywords_from_text
from repopilot.agent.nodes.repo_explorer import repo_explorer_node
from repopilot.agent.nodes.code_analyzer import code_analyzer_node, build_analysis_prompt


# ==============================================================================
# 1. State Tests
# ==============================================================================

def test_initial_investigation_state():
    """Verify clean initial state schema."""
    state: AgentState = {
        "repository": "test-owner/test-repo",
        "issue_number": 101,
        "status": "initialized",
        "errors": [],
        "relevant_files": [],
        "file_contents": {},
        "extracted_keywords": [],
    }
    assert state["repository"] == "test-owner/test-repo"
    assert state["issue_number"] == 101
    assert state["errors"] == []


def test_state_reducers():
    """Verify merge and append reducers."""
    assert append_list(["err1"], ["err2", "err1"]) == ["err1", "err2"]
    assert merge_dict({"a.py": "code1"}, {"b.py": "code2"}) == {"a.py": "code1", "b.py": "code2"}


# ==============================================================================
# 2. Issue Analyzer Node Tests
# ==============================================================================

def test_keyword_extraction():
    """Verify keyword extraction identifies backticks, functions, and exceptions."""
    text = "Crash in `calculate_total()` when calling `parse_data`. Throws ZeroDivisionError in math_calc.py"
    keywords = extract_keywords_from_text(text)

    assert "calculate_total" in keywords
    assert "parse_data" in keywords
    assert "ZeroDivisionError" in keywords
    assert "math_calc.py" in keywords


@pytest.mark.asyncio
async def test_issue_analyzer_node_success():
    """Verify issue analyzer node fetches issue details via GitHub MCP."""
    mock_mcp = MagicMock()
    mock_mcp.github.is_connected = True
    mock_mcp.github.get_issue = AsyncMock(return_value={
        "title": "Bug in `add_numbers()`",
        "body": "When adding negative values, ValueError is raised in calc.py",
    })

    state: AgentState = {"repository": "owner/my-repo", "issue_number": 42}
    result = await issue_analyzer_node(state, mcp_client=mock_mcp)

    assert result["status"] == "issue_analyzed"
    assert result["issue_title"] == "Bug in `add_numbers()`"
    assert "add_numbers" in result["extracted_keywords"]
    assert "ValueError" in result["extracted_keywords"]


@pytest.mark.asyncio
async def test_issue_analyzer_node_github_failure():
    """Verify issue analyzer records error when GitHub MCP returns an error."""
    mock_mcp = MagicMock()
    mock_mcp.github.is_connected = True
    mock_mcp.github.get_issue = AsyncMock(return_value={
        "is_error": True,
        "error": "Issue #999 not found",
    })

    state: AgentState = {"repository": "owner/my-repo", "issue_number": 999}
    result = await issue_analyzer_node(state, mcp_client=mock_mcp)

    assert result["status"] == "error"
    assert len(result["errors"]) >= 1
    assert "Issue #999 not found" in result["errors"][0]


# ==============================================================================
# 3. Repository Explorer Node Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_repo_explorer_node_success():
    """Verify repository explorer searches and reads relevant files."""
    mock_mcp = MagicMock()
    mock_mcp.filesystem.is_connected = True
    mock_mcp.filesystem.search_files = AsyncMock(return_value={
        "matches": [{"file_path": "src/calc.py", "line_number": 10, "line_content": "def add_numbers"}]
    })
    mock_mcp.filesystem.read_file = AsyncMock(return_value={
        "file_path": "src/calc.py",
        "content": "def add_numbers(a, b):\n    return a + b\n",
    })

    state: AgentState = {
        "repository": "owner/my-repo",
        "issue_number": 42,
        "extracted_keywords": ["add_numbers"],
        "relevant_files": [],
        "file_contents": {},
    }

    result = await repo_explorer_node(state, mcp_client=mock_mcp)

    assert result["status"] == "repo_explored"
    assert "src/calc.py" in result["relevant_files"]
    assert "def add_numbers" in result["file_contents"]["src/calc.py"]


@pytest.mark.asyncio
async def test_repo_explorer_empty_search():
    """Verify empty search results fallback to listing workspace files gracefully."""
    mock_mcp = MagicMock()
    mock_mcp.filesystem.is_connected = True
    mock_mcp.filesystem.search_files = AsyncMock(return_value={"matches": []})
    mock_mcp.filesystem.list_files = AsyncMock(return_value={
        "entries": [{"type": "file", "path": "main.py"}]
    })
    mock_mcp.filesystem.read_file = AsyncMock(return_value={
        "file_path": "main.py",
        "content": "print('hello')",
    })

    state: AgentState = {
        "repository": "owner/my-repo",
        "issue_number": 42,
        "extracted_keywords": ["non_existent_symbol"],
        "relevant_files": [],
        "file_contents": {},
    }

    result = await repo_explorer_node(state, mcp_client=mock_mcp)

    assert result["status"] == "repo_explored"
    assert "main.py" in result["relevant_files"]
    assert "main.py" in result["file_contents"]


# ==============================================================================
# 4. Code Analyzer Node Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_code_analyzer_node_with_mock_llm():
    """Verify code analyzer calls LLM and populates investigation summary."""
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=AIMessage(
        content="INVESTIGATION SUMMARY: Bug found in calc.py.\nSUGGESTED FIX: Add check for negative inputs."
    ))

    state: AgentState = {
        "repository": "owner/my-repo",
        "issue_number": 42,
        "issue_title": "Negative input error",
        "issue_description": "Negative numbers break add_numbers",
        "relevant_files": ["src/calc.py"],
        "file_contents": {"src/calc.py": "def add_numbers(a, b): return a + b"},
    }

    result = await code_analyzer_node(state, llm=mock_llm)

    assert result["status"] == "completed"
    assert "Bug found in calc.py" in result["investigation_summary"]


@pytest.mark.asyncio
async def test_code_analyzer_deterministic_fallback():
    """Verify deterministic fallback analysis works when no LLM is configured."""
    mock_failing_llm = MagicMock()
    mock_failing_llm.ainvoke = AsyncMock(side_effect=RuntimeError("API key not set"))

    state: AgentState = {
        "repository": "owner/my-repo",
        "issue_number": 42,
        "issue_title": "Fix division",
        "relevant_files": ["src/calc.py"],
        "extracted_keywords": ["division"],
    }

    result = await code_analyzer_node(state, llm=mock_failing_llm)

    assert result["status"] == "completed"
    assert "src/calc.py" in result["investigation_summary"]
    assert "Add unit test" in result["suggested_fix"]


# ==============================================================================
# 5. Pipeline Execution Test
# ==============================================================================

@pytest.mark.asyncio
async def test_full_investigation_graph_execution():
    """Verify sequential execution of issue_analyzer -> repo_explorer -> code_analyzer."""
    mock_mcp = MagicMock()
    mock_mcp.github.is_connected = True
    mock_mcp.github.get_issue = AsyncMock(return_value={
        "title": "Fix `multiply` logic",
        "body": "Wrong return value in math.py",
    })
    mock_mcp.filesystem.is_connected = True
    mock_mcp.filesystem.search_files = AsyncMock(return_value={
        "matches": [{"file_path": "math.py", "line_number": 1, "line_content": "def multiply"}]
    })
    mock_mcp.filesystem.read_file = AsyncMock(return_value={
        "file_path": "math.py",
        "content": "def multiply(a, b):\n    return a + b  # Bug!\n",
    })

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=AIMessage(
        content="INVESTIGATION SUMMARY: Operator typo on line 2.\nSUGGESTED FIX: Change + to *."
    ))

    # Async wrapper nodes for LangGraph
    async def run_issue_node(s):
        return await issue_analyzer_node(s, mcp_client=mock_mcp)

    async def run_explore_node(s):
        return await repo_explorer_node(s, mcp_client=mock_mcp)

    async def run_analyze_node(s):
        return await code_analyzer_node(s, llm=mock_llm)

    # Test pure investigation chain
    wf = StateGraph(AgentState)
    wf.add_node("issue_analyzer", run_issue_node)
    wf.add_node("repo_explorer", run_explore_node)
    wf.add_node("code_analyzer", run_analyze_node)
    wf.add_edge(START, "issue_analyzer")
    wf.add_edge("issue_analyzer", "repo_explorer")
    wf.add_edge("repo_explorer", "code_analyzer")
    wf.add_edge("code_analyzer", END)

    app = wf.compile()

    initial_state: AgentState = {
        "repository": "test-org/math-repo",
        "issue_number": 10,
        "status": "initialized",
    }

    final_state = await app.ainvoke(initial_state)

    assert final_state["status"] == "completed"
    assert final_state["issue_title"] == "Fix `multiply` logic"
    assert "math.py" in final_state["relevant_files"]
    assert "math.py" in final_state["file_contents"]
    assert "Operator typo" in final_state["investigation_summary"]
