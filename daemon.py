"""
RepoPilot Autonomous GitHub Daemon

Continuously monitors all repositories for the authenticated user (or specified repos).
Whenever a new issue is created, it automatically:
  1. Detects the new issue event.
  2. Clones the repository into an isolated sandbox.
  3. Uses Google Gemini to investigate and generate the fix.
  4. Runs pytest in the sandbox to verify all tests pass.
  5. Pushes a feature branch and opens a Pull Request on GitHub.
  6. Records the resolved issue to avoid duplicate processing.
"""

import sys
import os
import json
import time
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Set
from dotenv import load_dotenv
import httpx

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

from repopilot.agent.workflow import run_repopilot_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("repopilot.daemon")

PROCESSED_FILE = Path(__file__).parent / "processed_issues.json"


def load_processed_issues() -> Set[str]:
    """Loads set of issue IDs that have already been resolved (e.g. 'owner/repo#12')."""
    if PROCESSED_FILE.exists():
        try:
            with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data)
        except Exception:
            return set()
    return set()


def save_processed_issue(issue_key: str) -> None:
    """Saves a resolved issue ID to disk."""
    processed = load_processed_issues()
    processed.add(issue_key)
    with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(processed)), f, indent=2)


async def fetch_open_issues(token: str) -> List[Dict]:
    """Fetches all open issues across all repositories for the authenticated user."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "RepoPilot-Daemon",
    }
    async with httpx.AsyncClient() as client:
        try:
            # Fetch open issues created for the user or their repos
            resp = await client.get(
                "https://api.github.com/user/issues?filter=all&state=open&per_page=50",
                headers=headers,
                timeout=15.0,
            )
            if resp.status_code == 200:
                issues = resp.json()
                # Filter out Pull Requests (GitHub API returns PRs in issues endpoint)
                return [i for i in issues if "pull_request" not in i]
            else:
                logger.warning("GitHub API returned status %d: %s", resp.status_code, resp.text)
                return []
        except Exception as e:
            logger.error("Error connecting to GitHub API: %s", str(e))
            return []


async def process_single_issue(issue: Dict):
    """Processes a single new GitHub issue autonomously."""
    repo_name = issue["repository"]["full_name"]
    issue_num = issue["number"]
    issue_title = issue.get("title", "")
    issue_key = f"{repo_name}#{issue_num}"

    logger.info("=" * 70)
    logger.info("🚨 [DAEMON] NEW ISSUE DETECTED: %s - '%s'", issue_key, issue_title)
    logger.info("   Issue URL: %s", issue.get("html_url"))
    logger.info("=" * 70)

    # Determine local workspace directory (or auto-create under workspaces/)
    repo_slug = repo_name.split("/")[-1]
    workspace_dir = Path(__file__).parent / "workspaces" / repo_slug

    try:
        # Run full 14-node LangGraph pipeline autonomously
        result = await run_repopilot_pipeline(
            repository=repo_name,
            issue_number=issue_num,
            workspace_path=str(workspace_dir),
            max_retries=3,
            auto_approve=True,  # Daemon operates fully autonomously
            cleanup_on_finish=True,
        )

        status = result.get("status")
        if status == "pr_created":
            logger.info("🎉 [DAEMON] SUCCESS! Opened Pull Request for %s: %s", issue_key, result.get("pr_url"))
            save_processed_issue(issue_key)
        else:
            logger.warning("⚠️ [DAEMON] Workflow finished with status '%s' for %s", status, issue_key)
            # Mark as processed if resolved or max retries reached so it doesn't loop endlessly
            save_processed_issue(issue_key)

    except Exception as e:
        logger.error("❌ [DAEMON] Exception while processing %s: %s", issue_key, str(e), exc_info=True)


async def start_daemon(poll_interval: int = 30):
    """Main daemon loop polling GitHub for new issues."""
    token = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN", "")
    if not token:
        logger.error("GITHUB_PERSONAL_ACCESS_TOKEN is missing from environment. Please check .env.")
        return

    logger.info("=" * 70)
    logger.info("🤖 REPOPILOT AUTONOMOUS GITHUB DAEMON STARTED")
    logger.info("   Polling Interval: Every %d seconds", poll_interval)
    logger.info("   Monitoring: All repositories for authenticated user")
    logger.info("   Press Ctrl+C to stop the daemon at any time.")
    logger.info("=" * 70)

    # Preload existing issues into processed list on initial startup if file is empty
    # so we don't accidentally re-run very old archived issues
    processed_issues = load_processed_issues()
    if not PROCESSED_FILE.exists():
        initial_open_issues = await fetch_open_issues(token)
        for iss in initial_open_issues:
            key = f"{iss['repository']['full_name']}#{iss['number']}"
            processed_issues.add(key)
        with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(list(processed_issues)), f, indent=2)
        logger.info("Initialized baseline: Tracking %d existing issues.", len(processed_issues))

    while True:
        try:
            logger.info("🔍 [DAEMON] Checking for new issues across your repositories...")
            open_issues = await fetch_open_issues(token)
            processed_issues = load_processed_issues()

            for issue in open_issues:
                repo_name = issue["repository"]["full_name"]
                issue_num = issue["number"]
                issue_key = f"{repo_name}#{issue_num}"

                if issue_key not in processed_issues:
                    await process_single_issue(issue)
                    # Refresh processed set
                    processed_issues = load_processed_issues()

            await asyncio.sleep(poll_interval)

        except asyncio.CancelledError:
            logger.info("🛑 [DAEMON] Stopping daemon gracefully...")
            break
        except Exception as e:
            logger.error("Unexpected error in daemon loop: %s", str(e))
            await asyncio.sleep(poll_interval)


if __name__ == "__main__":
    interval = 30
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        interval = int(sys.argv[1])
    asyncio.run(start_daemon(poll_interval=interval))
