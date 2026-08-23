"""
Tests for LangGraph full debugging and PR workflow graph structure.
"""

from repopilot.agent.workflow import create_agent_workflow, compile_agent_workflow


def test_investigation_workflow_nodes_registered():
    """Verify all 14 agent nodes are present in the StateGraph definition."""
    workflow = create_agent_workflow()
    registered_nodes = set(workflow.nodes.keys())
    
    expected_nodes = {
        "issue_analyzer",
        "repo_explorer",
        "code_analyzer",
        "patch_generator",
        "patch_applier",
        "test_runner",
        "validator",
        "debug_analyzer",
        "human_approval",
        "git_branch_creator",
        "git_change_applier",
        "git_diff_validator",
        "git_commit",
        "git_push",
        "pr_creator",
    }
    
    assert expected_nodes.issubset(registered_nodes)


def test_investigation_workflow_compilation():
    """Verify that the full workflow compiles into an executable graph."""
    compiled = compile_agent_workflow()
    assert compiled is not None
