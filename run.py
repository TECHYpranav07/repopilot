"""
RepoPilot Universal CLI Runner

A single command-line tool to solve any GitHub issue on any repository.
Supports both interactive terminal prompts and command-line arguments.

Usage:
  1. Interactive mode:
     python run.py

  2. Command-line flag mode:
     python run.py --repo TECHYpranav07/ecommerce-cart-service --issue 5
"""

import sys
import os
import argparse
import asyncio
import subprocess
from pathlib import Path
from dotenv import load_dotenv

# Set UTF-8 encoding for Windows terminal
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

# Load environment variables
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

from repopilot.agent.workflow import run_repopilot_pipeline


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="RepoPilot: Autonomous AI Software Engineer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py
  python run.py --repo TECHYpranav07/ecommerce-cart-service --issue 5
  python run.py -r TECHYpranav07/repopilot-demo -i 1 --auto-approve
        """,
    )
    parser.add_argument(
        "-r", "--repo",
        type=str,
        help="GitHub repository in 'owner/repo' format (e.g. TECHYpranav07/ecommerce-cart-service)",
    )
    parser.add_argument(
        "-i", "--issue",
        type=int,
        help="GitHub issue number to solve (e.g. 5)",
    )
    parser.add_argument(
        "-w", "--workspace",
        type=str,
        default=None,
        help="Local workspace path (defaults to ./workspaces/<repo_name>)",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        default=True,
        help="Automatically approve Pull Request creation when tests pass (default: True)",
    )
    parser.add_argument(
        "--interactive-approval",
        action="store_true",
        help="Prompt for manual human approval before pushing PR",
    )
    return parser.parse_args()


def sync_local_workspace(workspace_dir: Path, repo_name: str) -> None:
    """Clones or pulls the latest main branch for the workspace."""
    token = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN", "")
    authenticated_url = f"https://{repo_name.split('/')[0]}:{token}@github.com/{repo_name}.git" if token else f"https://github.com/{repo_name}.git"

    if not workspace_dir.exists():
        print(f"📥 Cloning repository into '{workspace_dir}'...")
        workspace_dir.parent.mkdir(parents=True, exist_ok=True)
        res = subprocess.run(["git", "clone", authenticated_url, str(workspace_dir)], capture_output=True, text=True)
        if res.returncode == 0:
            print("✅ Repository cloned successfully.")
        else:
            print(f"⚠️ Notice during clone: {res.stderr.strip()}")
    else:
        if (workspace_dir / ".git").exists():
            print("🔄 Pulling latest changes from remote main branch...")
            subprocess.run(["git", "checkout", "main"], cwd=workspace_dir, capture_output=True)
            subprocess.run(["git", "pull", "origin", "main"], cwd=workspace_dir, capture_output=True)


async def main():
    args = parse_arguments()

    print("=" * 70)
    print("      🚀 REPOPILOT: AUTONOMOUS AI SOFTWARE ENGINEER")
    print("=" * 70)

    # 1. Interactive input if not provided via flags
    repo_name = args.repo
    if not repo_name:
        default_repo = "TECHYpranav07/ecommerce-cart-service"
        user_in = input(f"👉 Enter GitHub Repository (owner/repo) [{default_repo}]: ").strip()
        repo_name = user_in if user_in else default_repo

    issue_num = args.issue
    if not issue_num:
        user_in = input("👉 Enter GitHub Issue Number to solve (e.g. 1): ").strip()
        while not user_in.isdigit():
            print("❌ Please enter a valid issue number.")
            user_in = input("👉 Enter GitHub Issue Number to solve (e.g. 1): ").strip()
        issue_num = int(user_in)

    auto_approve = not args.interactive_approval

    # Determine local workspace directory
    repo_slug = repo_name.split("/")[-1]
    workspace_path = Path(args.workspace) if args.workspace else Path(__file__).parent / "workspaces" / repo_slug

    # Sync workspace
    sync_local_workspace(workspace_path, repo_name)

    print("\n" + "-" * 70)
    print(f"🎯 Target Repository: https://github.com/{repo_name}")
    print(f"📌 Target Issue:      https://github.com/{repo_name}/issues/{issue_num}")
    print(f"📁 Local Workspace:   {workspace_path.resolve()}")
    print(f"🧠 Active LLM Model:  Google Gemini ({os.getenv('LLM_MODEL', 'gemini-3.6-flash')})")
    print("-" * 70 + "\n")

    print("⚡ Starting autonomous investigation, patch synthesis, and test loop...\n")

    # Run the full RepoPilot pipeline
    result = await run_repopilot_pipeline(
        repository=repo_name,
        issue_number=issue_num,
        workspace_path=str(workspace_path),
        max_retries=3,
        auto_approve=auto_approve,
        cleanup_on_finish=True,
    )

    # Print final summary
    print("\n" + "=" * 70)
    print("🏆 REPOPILOT WORKFLOW EXECUTION COMPLETE")
    print("=" * 70)
    print(f"Final Status:            {result.get('status')}")
    print(f"Issue Resolved:          #{result.get('issue_number')} - {result.get('issue_title')}")
    print(f"Files Modified:          {result.get('modified_files')}")
    print(f"Tests Passed:            {result.get('test_passed')} (Exit Code: {result.get('test_exit_code')})")
    print(f"Debugging Retries Used:  {result.get('retry_count')}")
    print(f"Feature Branch Created:  {result.get('branch_name')}")
    print(f"Git Commit SHA:          {result.get('commit_sha')}")

    if result.get("pr_url"):
        print(f"\n🎉 PULL REQUEST OPENED LIVE ON GITHUB:")
        print(f"👉 {result.get('pr_url')}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
