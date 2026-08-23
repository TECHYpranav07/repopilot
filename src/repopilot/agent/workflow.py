"""
RepoPilot Agent Workflow Orchestrator.
Builds and compiles the complete 14-node LangGraph StateGraph pipeline.
"""

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from langgraph.graph import StateGraph, START, END

from repopilot.agent.state import AgentState
from repopilot.agent.workspace import create_isolated_workspace, cleanup_isolated_workspace
from repopilot.mcp.client import RepoPilotMCPClient

# Import all 14 nodes
from repopilot.agent.nodes.issue_analyzer import issue_analyzer_node
from repopilot.agent.nodes.repo_explorer import repo_explorer_node
from repopilot.agent.nodes.code_analyzer import code_analyzer_node
from repopilot.agent.nodes.patch_generator import patch_generator_node
from repopilot.agent.nodes.patch_applier import patch_applier_node
from repopilot.agent.nodes.test_runner import test_runner_node
from repopilot.agent.nodes.validator import validator_node, should_continue_debugging
from repopilot.agent.nodes.debug_analyzer import debug_analyzer_node
from repopilot.agent.nodes.human_approval import human_approval_node, route_after_approval
from repopilot.agent.nodes.git_branch_creator import git_branch_creator_node
from repopilot.agent.nodes.git_change_applier import git_change_applier_node
from repopilot.agent.nodes.git_diff_validator import git_diff_validator_node
from repopilot.agent.nodes.git_commit import git_commit_node
from repopilot.agent.nodes.git_push import git_push_node
from repopilot.agent.nodes.pr_creator import pr_creator_node

logger = logging.getLogger("repopilot.agent.workflow")


def create_agent_workflow(
    mcp_client: Optional[RepoPilotMCPClient] = None,
    llm: Optional[Any] = None,
) -> StateGraph:
    """
    Constructs the complete 14-node LangGraph StateGraph with conditional retry
    and human-in-the-loop approval routing.
    """
    workflow = StateGraph(AgentState)

    # Define async wrappers for nodes with dependencies
    async def _issue_analyzer(state: AgentState) -> Dict[str, Any]:
        return await issue_analyzer_node(state, mcp_client=mcp_client)

    async def _repo_explorer(state: AgentState) -> Dict[str, Any]:
        return await repo_explorer_node(state, mcp_client=mcp_client)

    async def _code_analyzer(state: AgentState) -> Dict[str, Any]:
        return await code_analyzer_node(state, llm=llm)

    async def _patch_generator(state: AgentState) -> Dict[str, Any]:
        return await patch_generator_node(state, llm=llm)

    async def _debug_analyzer(state: AgentState) -> Dict[str, Any]:
        return await debug_analyzer_node(state, llm=llm)

    async def _pr_creator(state: AgentState) -> Dict[str, Any]:
        return await pr_creator_node(state, mcp_client=mcp_client)

    # 1. Register Investigation Nodes
    workflow.add_node("issue_analyzer", _issue_analyzer)
    workflow.add_node("repo_explorer", _repo_explorer)
    workflow.add_node("code_analyzer", _code_analyzer)

    # 2. Register Sandboxed Patch & Testing Loop Nodes
    workflow.add_node("patch_generator", _patch_generator)
    workflow.add_node("patch_applier", patch_applier_node)
    workflow.add_node("test_runner", test_runner_node)
    workflow.add_node("validator", validator_node)
    workflow.add_node("debug_analyzer", _debug_analyzer)

    # 3. Register Human Approval Gatekeeper Node
    workflow.add_node("human_approval", human_approval_node)

    # 4. Register Post-Approval Git & GitHub Nodes
    workflow.add_node("git_branch_creator", git_branch_creator_node)
    workflow.add_node("git_change_applier", git_change_applier_node)
    workflow.add_node("git_diff_validator", git_diff_validator_node)
    workflow.add_node("git_commit", git_commit_node)
    workflow.add_node("git_push", git_push_node)
    workflow.add_node("pr_creator", _pr_creator)

    # --------------------------------------------------------------------------
    # Connect Graph Edges
    # --------------------------------------------------------------------------

    # Linear investigation pipeline
    workflow.add_edge(START, "issue_analyzer")
    workflow.add_edge("issue_analyzer", "repo_explorer")
    workflow.add_edge("repo_explorer", "code_analyzer")
    workflow.add_edge("code_analyzer", "patch_generator")

    # Patch execution pipeline
    workflow.add_edge("patch_generator", "patch_applier")
    workflow.add_edge("patch_applier", "test_runner")
    workflow.add_edge("test_runner", "validator")

    # Conditional Validation Edge: Pass -> Human Approval, Fail -> Debug Retry or End
    workflow.add_conditional_edges(
        "validator",
        should_continue_debugging,
        {
            "human_approval": "human_approval",
            "debug_analyzer": "debug_analyzer",
            "failed": END,
        },
    )

    # Cyclic feedback edge: Debug Analyzer -> Patch Generator
    workflow.add_edge("debug_analyzer", "patch_generator")

    # Conditional Human Approval Edge: Approved -> Git Pipeline, Rejected -> End
    workflow.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {
            "git_branch_creator": "git_branch_creator",
            "rejected": END,
        },
    )

    # Post-approval Git & GitHub write pipeline
    workflow.add_edge("git_branch_creator", "git_change_applier")
    workflow.add_edge("git_change_applier", "git_diff_validator")
    workflow.add_edge("git_diff_validator", "git_commit")
    workflow.add_edge("git_commit", "git_push")
    workflow.add_edge("git_push", "pr_creator")
    workflow.add_edge("pr_creator", END)

    return workflow


def compile_agent_workflow(
    mcp_client: Optional[RepoPilotMCPClient] = None,
    llm: Optional[Any] = None,
) -> Any:
    """Compiles and returns the runnable LangGraph workflow."""
    workflow = create_agent_workflow(mcp_client=mcp_client, llm=llm)
    return workflow.compile()


async def run_repopilot_pipeline(
    repository: str,
    issue_number: int,
    workspace_path: str | Path = "./workspaces",
    issue_title: Optional[str] = None,
    issue_description: Optional[str] = None,
    max_retries: int = 3,
    auto_approve: bool = False,
    mcp_client: Optional[RepoPilotMCPClient] = None,
    llm: Optional[Any] = None,
    cleanup_on_finish: bool = False,
) -> Dict[str, Any]:
    """
    Executes the complete RepoPilot pipeline from issue intake to PR opening.
    """
    orig_path = Path(workspace_path).resolve()
    isolated_path = create_isolated_workspace(orig_path)

    initial_state: AgentState = {
        "repository": repository,
        "issue_number": issue_number,
        "issue_title": issue_title,
        "issue_description": issue_description,
        "original_workspace_path": str(orig_path),
        "isolated_workspace_path": str(isolated_path),
        "retry_count": 0,
        "max_retries": max_retries,
        "human_approved": True if auto_approve else None,
        "approval_status": "approved" if auto_approve else "pending",
        "status": "initialized",
        "errors": [],
        "relevant_files": [],
        "file_contents": {},
        "extracted_keywords": [],
        "modified_files": [],
    }

    try:
        if mcp_client and mcp_client.filesystem.is_connected:
            app = compile_agent_workflow(mcp_client=mcp_client, llm=llm)
            final_state = await app.ainvoke(initial_state)
            return final_state

        async with RepoPilotMCPClient(workspace_path=str(isolated_path)) as client:
            app = compile_agent_workflow(mcp_client=client, llm=llm)
            final_state = await app.ainvoke(initial_state)
            return final_state

    finally:
        if cleanup_on_finish:
            cleanup_isolated_workspace(isolated_path)


# Backward compatibility aliases
create_workflow = create_agent_workflow
compile_workflow = compile_agent_workflow
run_investigation = run_repopilot_pipeline
