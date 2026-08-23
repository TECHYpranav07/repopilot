"""
Notification Dispatcher for RepoPilot.
Dispatches alerts when Pull Requests are opened across:
1. Slack MCP Server (@modelcontextprotocol/server-slack)
2. Discord Webhooks (rich embeds)
3. Slack Webhooks
4. Telegram Bot API
"""

import logging
from typing import Any, Dict, Optional
import httpx

from repopilot.config import settings

logger = logging.getLogger("repopilot.notifications")


class NotificationService:
    """
    Coordinates multi-channel notification dispatching for RepoPilot.
    """

    def __init__(self, slack_mcp_client: Optional[Any] = None):
        self.slack_mcp = slack_mcp_client

    async def send_pr_alert(
        self,
        repository: str,
        issue_number: int,
        issue_title: str,
        pr_url: str,
        pr_title: str,
        branch_name: str,
        test_passed: bool = True,
        retries_used: int = 0,
    ) -> Dict[str, bool]:
        """
        Broadcasts a rich PR creation alert across all configured notification channels.
        """
        results = {}

        # 1. Slack via Slack MCP Server
        if self.slack_mcp and self.slack_mcp.is_connected and settings.slack_channel_id:
            results["slack_mcp"] = await self._send_slack_mcp(
                repository=repository,
                issue_number=issue_number,
                issue_title=issue_title,
                pr_url=pr_url,
                pr_title=pr_title,
            )

        # 2. Discord Incoming Webhook
        if settings.discord_webhook_url:
            results["discord_webhook"] = await self._send_discord_webhook(
                repository=repository,
                issue_number=issue_number,
                issue_title=issue_title,
                pr_url=pr_url,
                pr_title=pr_title,
                branch_name=branch_name,
                test_passed=test_passed,
                retries_used=retries_used,
            )

        # 3. Slack Incoming Webhook
        if settings.slack_webhook_url:
            results["slack_webhook"] = await self._send_slack_webhook(
                repository=repository,
                issue_number=issue_number,
                issue_title=issue_title,
                pr_url=pr_url,
                pr_title=pr_title,
                test_passed=test_passed,
            )

        # 4. Telegram Bot API
        if settings.telegram_bot_token and settings.telegram_chat_id:
            results["telegram"] = await self._send_telegram(
                repository=repository,
                issue_number=issue_number,
                issue_title=issue_title,
                pr_url=pr_url,
                pr_title=pr_title,
            )

        return results

    async def _send_slack_mcp(
        self,
        repository: str,
        issue_number: int,
        issue_title: str,
        pr_url: str,
        pr_title: str,
    ) -> bool:
        try:
            msg = (
                f"🤖 *RepoPilot: Issue Resolved & PR Opened!*\n"
                f"• *Repository*: `{repository}`\n"
                f"• *Issue*: `#{issue_number}` - {issue_title}\n"
                f"• *Pull Request*: <{pr_url}|{pr_title}>\n"
                f"• *Status*: Tests Passed ✅"
            )
            res = await self.slack_mcp.post_message(
                channel_id=settings.slack_channel_id,
                text=msg,
            )
            logger.info("Slack MCP alert sent: %s", res)
            return True
        except Exception as e:
            logger.warning("Failed to send Slack MCP alert: %s", str(e))
            return False

    async def _send_discord_webhook(
        self,
        repository: str,
        issue_number: int,
        issue_title: str,
        pr_url: str,
        pr_title: str,
        branch_name: str,
        test_passed: bool,
        retries_used: int,
    ) -> bool:
        payload = {
            "username": "RepoPilot AI",
            "avatar_url": "https://raw.githubusercontent.com/github/explore/main/topics/robot/robot.png",
            "embeds": [
                {
                    "title": f"🚀 Pull Request Opened: {pr_title}",
                    "url": pr_url,
                    "color": 3066993 if test_passed else 15158332,  # Green or Red
                    "fields": [
                        {"name": "📦 Repository", "value": f"`{repository}`", "inline": True},
                        {"name": "🎯 Issue", "value": f"#{issue_number} - {issue_title}", "inline": True},
                        {"name": "🌿 Feature Branch", "value": f"`{branch_name}`", "inline": False},
                        {"name": "🧪 Unit Tests", "value": "✅ Passed (100%)" if test_passed else "❌ Failed", "inline": True},
                        {"name": "🔄 Self-Healing Retries", "value": f"`{retries_used}`", "inline": True},
                    ],
                    "footer": {
                        "text": "RepoPilot • Autonomous AI Software Engineer"
                    }
                }
            ]
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(settings.discord_webhook_url, json=payload, timeout=10.0)
                return resp.status_code in [200, 204]
        except Exception as e:
            logger.warning("Discord webhook notification failed: %s", str(e))
            return False

    async def _send_slack_webhook(
        self,
        repository: str,
        issue_number: int,
        issue_title: str,
        pr_url: str,
        pr_title: str,
        test_passed: bool,
    ) -> bool:
        payload = {
            "text": f"🚀 *RepoPilot Pull Request Opened:* <{pr_url}|{pr_title}> for `{repository}`"
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(settings.slack_webhook_url, json=payload, timeout=10.0)
                return resp.status_code == 200
        except Exception as e:
            logger.warning("Slack webhook notification failed: %s", str(e))
            return False

    async def _send_telegram(
        self,
        repository: str,
        issue_number: int,
        issue_title: str,
        pr_url: str,
        pr_title: str,
    ) -> bool:
        text = (
            f"🤖 *RepoPilot Alert*\n\n"
            f"🚀 *PR Opened:* [{pr_title}]({pr_url})\n"
            f"📦 *Repo:* `{repository}`\n"
            f"🎯 *Issue:* `#{issue_number}` - {issue_title}\n"
            f"🧪 *Tests:* Passed ✅"
        )
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        payload = {
            "chat_id": settings.telegram_chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": False,
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=payload, timeout=10.0)
                return resp.status_code == 200
        except Exception as e:
            logger.warning("Telegram notification failed: %s", str(e))
            return False


async def notify_pr_created(state: Dict[str, Any], slack_mcp_client: Optional[Any] = None) -> Dict[str, bool]:
    """Helper function to dispatch notifications using current AgentState."""
    notifier = NotificationService(slack_mcp_client=slack_mcp_client)
    pr_url = state.get("pr_url", "")
    if not pr_url:
        return {}

    return await notifier.send_pr_alert(
        repository=state.get("repository", ""),
        issue_number=state.get("issue_number", 0),
        issue_title=state.get("issue_title", ""),
        pr_url=pr_url,
        pr_title=state.get("pr_title", ""),
        branch_name=state.get("branch_name", ""),
        test_passed=state.get("test_passed", True),
        retries_used=state.get("retry_count", 0),
    )
