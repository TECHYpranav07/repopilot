"""
Tests for AgentState structure and helper reducers.
"""

from repopilot.agent.state import AgentState, replace_list, merge_dict, append_list


def test_agent_state_fields(sample_agent_state: AgentState):
    """Verify that sample agent state contains all required investigation keys."""
    assert sample_agent_state["repository"] == "test-org/sample-repo"
    assert sample_agent_state["issue_number"] == 42
    assert "ZeroDivisionError" in sample_agent_state["extracted_keywords"]
    assert "src/math_calc.py" in sample_agent_state["relevant_files"]


def test_replace_list_reducer():
    """Verify list replacement logic."""
    original = ["file1.py"]
    updated = ["file1.py", "file2.py"]
    assert replace_list(original, updated) == updated
    assert replace_list(original, None) == original


def test_merge_dict_reducer():
    """Verify dictionary merge logic."""
    d1 = {"a.py": "code a"}
    d2 = {"b.py": "code b"}
    merged = merge_dict(d1, d2)
    assert merged == {"a.py": "code a", "b.py": "code b"}


def test_append_list_reducer():
    """Verify list append deduplication logic."""
    l1 = ["err1"]
    l2 = ["err2", "err1"]
    appended = append_list(l1, l2)
    assert appended == ["err1", "err2"]
