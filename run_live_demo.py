"""
RepoPilot Live Demonstration Script

Demonstrates the entire 14-node agentic workflow using:
1. Live Gemini 3.6 Flash LLM for root-cause diagnosis and patch synthesis.
2. Sandboxed workspace isolation (original sample repo remains safe).
3. Live pytest execution & automated test validation.
4. Human approval checkpoint.
5. Branch, commit, and Pull Request formatting.
"""

import sys
import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Set UTF-8 encoding for stdout on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

# Load configured environment variables
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

from repopilot.agent.workflow import run_repopilot_pipeline

async def main():
    print("=" * 65)
    print("REPOPILOT LIVE AGENT WORKFLOW DEMONSTRATION")
    print("=" * 65)

    sample_repo_path = Path(__file__).parent / "workspaces" / "sample_math_repo"
    
    print(f"\nTarget Local Repository: {sample_repo_path.resolve()}")
    print("Active LLM Provider: Google Gemini (gemini-3.6-flash)")
    print("\nStarting autonomous agent pipeline...\n")

    # Run the full pipeline
    result = await run_repopilot_pipeline(
        repository="sample-org/math-calculator",
        issue_number=101,
        workspace_path=str(sample_repo_path),
        issue_title="Fix ZeroDivisionError in calculate_average([])",
        issue_description="When calling calculate_average([]) with an empty list in src/calculator.py, the function crashes with ZeroDivisionError: division by zero. It should return 0.0 for empty inputs.",
        max_retries=3,
        auto_approve=True,  # Simulate human reviewer approving the verified fix
        cleanup_on_finish=True,
    )

    print("\n" + "=" * 65)
    print("REPOPILOT EXECUTION COMPLETE")
    print("=" * 65)
    print(f"Final Status:           {result.get('status')}")
    print(f"Issue Analyzed:         #{result.get('issue_number')} - {result.get('issue_title')}")
    print(f"Relevant Files:         {result.get('relevant_files')}")
    print(f"Investigation Summary:  {result.get('investigation_summary')}")
    print(f"\nProposed Patch:\n{result.get('proposed_patch')}")
    print(f"\nTest Suite Result:      {'PASSED (Exit Code 0)' if result.get('test_passed') else 'FAILED'}")
    print(f"Debugging Retries Used: {result.get('retry_count')}")
    print(f"Git Feature Branch:     {result.get('branch_name')}")
    print(f"Commit Message:         {result.get('commit_message', '').splitlines()[0] if result.get('commit_message') else 'N/A'}")
    print(f"Pull Request Title:     {result.get('pr_title')}")
    print(f"Pull Request URL:       {result.get('pr_url')}")
    print("=" * 65)

if __name__ == "__main__":
    asyncio.run(main())
