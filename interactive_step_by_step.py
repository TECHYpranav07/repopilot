"""
RepoPilot Interactive Step-by-Step Visualizer

Allows the user to manually step through all 8 stages of the AI agent workflow
one by one, inspecting inputs, outputs, sandboxing, and approving the final PR.
"""

import sys
import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

from repopilot.agent.state import AgentState
from repopilot.agent.workspace import create_isolated_workspace, cleanup_isolated_workspace
from repopilot.mcp.client import RepoPilotMCPClient
from repopilot.agent.nodes.issue_analyzer import issue_analyzer_node
from repopilot.agent.nodes.repo_explorer import repo_explorer_node
from repopilot.agent.nodes.code_analyzer import code_analyzer_node
from repopilot.agent.nodes.patch_generator import patch_generator_node
from repopilot.agent.nodes.patch_applier import patch_applier_node
from repopilot.agent.nodes.test_runner import test_runner_node
from repopilot.agent.nodes.validator import validator_node
from repopilot.agent.nodes.git_branch_creator import git_branch_creator_node
from repopilot.agent.nodes.git_change_applier import git_change_applier_node
from repopilot.agent.nodes.git_diff_validator import git_diff_validator_node
from repopilot.agent.nodes.git_commit import git_commit_node
from repopilot.agent.nodes.git_push import git_push_node
from repopilot.agent.nodes.pr_creator import pr_creator_node


def pause(prompt_text: str = "\n👉 Press [Enter] to proceed to the next step..."):
    input(prompt_text)
    print("\n" + "-" * 70)


async def run_interactive_steps():
    print("=" * 70)
    print("      🧭 REPOPILOT INTERACTIVE STEP-BY-STEP WORKFLOW")
    print("=" * 70)

    repo_name = "TECHYpranav07/repopilot-demo"
    issue_num = 1
    workspace_path = Path(__file__).parent / "workspaces" / "repopilot-demo"

    print(f"Target GitHub Repo:  https://github.com/{repo_name}")
    print(f"Target GitHub Issue: #{issue_num}")
    print(f"Local Workspace:     {workspace_path.resolve()}")
    print("=" * 70)

    pause("👉 Press [Enter] to start Step 1 (Connecting to MCP & Fetching Issue)...")

    # =========================================================================
    # STEP 1: INITIALIZE MCP CLIENT & FETCH ISSUE
    # =========================================================================
    print("🔹 [STEP 1/8] Connecting to MCP Client and Fetching Issue Details...")
    
    isolated_path = create_isolated_workspace(workspace_path)
    print(f"   [Sandbox] Created temporary sandbox at:\n   {isolated_path}")

    state: AgentState = {
        "repository": repo_name,
        "issue_number": issue_num,
        "original_workspace_path": str(workspace_path.resolve()),
        "isolated_workspace_path": str(isolated_path),
        "retry_count": 0,
        "max_retries": 3,
        "status": "initialized",
        "errors": [],
        "relevant_files": [],
        "file_contents": {},
        "extracted_keywords": [],
        "modified_files": [],
    }

    async with RepoPilotMCPClient(workspace_path=str(isolated_path)) as mcp_client:
        # Step 1: Issue Analysis
        res1 = await issue_analyzer_node(state, mcp_client=mcp_client)
        state.update(res1)

        print(f"\n   ✅ Fetched Issue #{state.get('issue_number')}: {state.get('issue_title')}")
        print(f"   📝 Description:\n   {state.get('issue_description')}")
        print(f"   🔑 Extracted Keywords: {state.get('extracted_keywords')}")

        pause()

        # =====================================================================
        # STEP 2: REPOSITORY EXPLORATION
        # =====================================================================
        print("🔹 [STEP 2/8] Searching Codebase via Filesystem MCP...")
        res2 = await repo_explorer_node(state, mcp_client=mcp_client)
        state.update(res2)

        print(f"   ✅ Relevant Files Discovered: {state.get('relevant_files')}")
        for f, c in state.get("file_contents", {}).items():
            print(f"\n   📄 Content of '{f}':\n" + "-" * 40)
            print(c.strip())
            print("-" * 40)

        pause()

        # =====================================================================
        # STEP 3: CODE ANALYSIS & DIAGNOSIS
        # =====================================================================
        print("🔹 [STEP 3/8] Sending Code & Issue to Gemini 3.6 Flash for Diagnosis...")
        res3 = await code_analyzer_node(state)
        state.update(res3)

        print(f"\n   🧠 AI Investigation Summary:\n   {state.get('investigation_summary')}")
        print(f"\n   💡 AI Suggested Fix Strategy:\n   {state.get('suggested_fix')}")

        pause()

        # =====================================================================
        # STEP 4: GENERATE UNIFIED DIFF PATCH
        # =====================================================================
        print("🔹 [STEP 4/8] Generating Unified Diff Patch with Gemini 3.6 Flash...")
        res4 = await patch_generator_node(state)
        state.update(res4)

        print(f"\n   🛠️ Synthesized Patch:\n" + "=" * 40)
        print(state.get("proposed_patch"))
        print("=" * 40)

        pause()

        # =====================================================================
        # STEP 5: APPLY PATCH & RUN PYTEST IN SANDBOX
        # =====================================================================
        print("🔹 [STEP 5/8] Applying Patch inside Isolated Sandbox & Running Pytest...")
        res5_apply = await patch_applier_node(state)
        state.update(res5_apply)

        res5_test = await test_runner_node(state)
        state.update(res5_test)

        res5_val = await validator_node(state)
        state.update(res5_val)

        print(f"   📁 Modified Files: {state.get('modified_files')}")
        print(f"   🧪 Pytest Exit Code: {state.get('test_exit_code')} (Passed: {state.get('test_passed')})")
        print(f"\n   📋 Pytest Console Output:\n" + "-" * 40)
        print(state.get("test_stdout", "").strip() or state.get("test_stderr", "").strip())
        print("-" * 40)

        pause()

        # =====================================================================
        # STEP 6: HUMAN APPROVAL GATEKEEPER
        # =====================================================================
        print("🔹 [STEP 6/8] 🛑 HUMAN REVIEW & GOVERNANCE CHECKPOINT")
        print("   Review the proposed changes above:")
        print(f"   - Target Issue:    #{state.get('issue_number')} ({state.get('issue_title')})")
        print(f"   - Files to Change: {state.get('modified_files')}")
        print(f"   - Tests Status:    {'PASSED ✅' if state.get('test_passed') else 'FAILED ❌'}")
        
        user_decision = input("\n👉 Do you approve creating a Pull Request on GitHub? (Type 'APPROVE' or 'REJECT'): ").strip().upper()

        if user_decision != "APPROVE":
            print("\n❌ Decision: REJECTED.")
            print("🛑 Workflow stopped immediately. Zero Git branch, commit, or GitHub changes made!")
            cleanup_isolated_workspace(isolated_path)
            return

        print("\n✅ Decision: APPROVED by Human Reviewer! Proceeding to Git & GitHub operations...")
        state["human_approved"] = True
        state["approval_status"] = "approved"

        pause()

        # =====================================================================
        # STEP 7: GIT BRANCH, STAGE, VALIDATE & COMMIT
        # =====================================================================
        print("🔹 [STEP 7/8] Creating Safe Git Feature Branch and Commit...")
        res7_branch = await git_branch_creator_node(state)
        state.update(res7_branch)

        res7_stage = await git_change_applier_node(state)
        state.update(res7_stage)

        res7_diff = await git_diff_validator_node(state)
        state.update(res7_diff)

        res7_commit = await git_commit_node(state)
        state.update(res7_commit)

        print(f"   🌿 Feature Branch: {state.get('branch_name')}")
        print(f"   🛡️ Pre-Commit Diff Guard: VALIDATED")
        print(f"   📝 Commit Hash:    [{state.get('commit_sha')}]")
        print(f"   💬 Commit Message: {state.get('commit_message').splitlines()[0]}")

        pause()

        # =====================================================================
        # STEP 8: PUSH BRANCH & OPEN GITHUB PULL REQUEST
        # =====================================================================
        print("🔹 [STEP 8/8] Pushing Branch to Origin and Opening GitHub Pull Request...")
        res8_push = await git_push_node(state)
        state.update(res8_push)

        res8_pr = await pr_creator_node(state, mcp_client=mcp_client)
        state.update(res8_pr)

        print("\n" + "=" * 70)
        print("🎉 PULL REQUEST CREATED ON GITHUB!")
        print("=" * 70)
        print(f"🔗 PR URL:    {state.get('pr_url')}")
        print(f"📌 PR Title:  {state.get('pr_title')}")
        print("=" * 70)

    # Cleanup sandbox
    cleanup_isolated_workspace(isolated_path)
    print("\n🧹 Temporary sandbox cleaned up. Original repo is pristine.\n")


if __name__ == "__main__":
    asyncio.run(run_interactive_steps())
