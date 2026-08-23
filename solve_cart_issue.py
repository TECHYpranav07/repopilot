"""
RepoPilot Execution Script for ecommerce-cart-service Issue #1

Target Repository: TECHYpranav07/ecommerce-cart-service
Target Issue:      #1 (Fetched via GitHub MCP)
Local Workspace:   workspaces/ecommerce-cart-service
"""

import sys
import asyncio
from pathlib import Path
from dotenv import load_dotenv

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

from repopilot.agent.workflow import run_repopilot_pipeline

async def main():
    print("=" * 70)
    print("🚀 REPOPILOT: SOLVING ECOMMERCE CART ISSUE #1")
    print("=" * 70)

    repo_name = "TECHYpranav07/ecommerce-cart-service"
    issue_num = 1
    workspace_path = Path(__file__).parent / "workspaces" / "ecommerce-cart-service"

    print(f"Target Remote Repository: https://github.com/{repo_name}")
    print(f"Target GitHub Issue:      https://github.com/{repo_name}/issues/{issue_num}")
    print(f"Target Local Workspace:   {workspace_path.resolve()}")
    print("Active LLM:               Google Gemini (gemini-3.6-flash)")
    print("\nStarting autonomous agent workflow with GitHub MCP...\n")

    result = await run_repopilot_pipeline(
        repository=repo_name,
        issue_number=issue_num,
        workspace_path=str(workspace_path),
        max_retries=3,
        auto_approve=True,  # Automatically approve Pull Request creation upon passing tests
        cleanup_on_finish=True,
    )

    print("\n" + "=" * 70)
    print("🏆 GITHUB WORKFLOW EXECUTION COMPLETE")
    print("=" * 70)
    print(f"Final Status:            {result.get('status')}")
    print(f"Issue Resolved:          #{result.get('issue_number')} - {result.get('issue_title')}")
    print(f"Files Modified:          {result.get('modified_files')}")
    print(f"Tests Passed:            {result.get('test_passed')} (Exit code: {result.get('test_exit_code')})")
    print(f"Debugging Retries Used:  {result.get('retry_count')}")
    print(f"Feature Branch Created:  {result.get('branch_name')}")
    print(f"Git Commit SHA:          {result.get('commit_sha')}")
    print(f"Pull Request URL:        {result.get('pr_url')}")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(main())
