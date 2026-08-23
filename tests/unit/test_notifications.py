import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from repopilot.notifications.notifier import NotificationService, notify_pr_created
from repopilot.mcp.slack_client import SlackMCPClient


@pytest.mark.asyncio
async def test_slack_mcp_client_unconfigured():
    client = SlackMCPClient(bot_token=None, team_id=None)
    assert not client.is_configured
    assert not client.is_connected
    # Connect should safely return when unconfigured
    await client.connect()
    assert not client.is_connected


@pytest.mark.asyncio
async def test_notification_service_slack_mcp(monkeypatch):
    mock_slack = AsyncMock()
    mock_slack.is_connected = True
    mock_slack.post_message = AsyncMock(return_value={"ok": True})

    monkeypatch.setattr("repopilot.config.settings.slack_channel_id", "C12345678")

    notifier = NotificationService(slack_mcp_client=mock_slack)
    res = await notifier.send_pr_alert(
        repository="owner/repo",
        issue_number=1,
        issue_title="Bug Title",
        pr_url="https://github.com/owner/repo/pull/2",
        pr_title="fix: Bug Title",
        branch_name="repopilot/fix-1",
        test_passed=True,
    )

    assert res.get("slack_mcp") is True
    mock_slack.post_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_notification_service_discord_webhook(monkeypatch):
    monkeypatch.setattr("repopilot.config.settings.discord_webhook_url", "https://discord.com/api/webhooks/123/abc")

    notifier = NotificationService()

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_resp = MagicMock()
        mock_resp.status_code = 204
        mock_post.return_value = mock_resp

        res = await notifier.send_pr_alert(
            repository="owner/repo",
            issue_number=1,
            issue_title="Bug Title",
            pr_url="https://github.com/owner/repo/pull/2",
            pr_title="fix: Bug Title",
            branch_name="repopilot/fix-1",
        )

        assert res.get("discord_webhook") is True
        mock_post.assert_awaited_once()


@pytest.mark.asyncio
async def test_notify_pr_created_helper():
    state = {
        "repository": "owner/repo",
        "issue_number": 5,
        "issue_title": "Tax calculation error",
        "pr_url": "https://github.com/owner/repo/pull/6",
        "pr_title": "fix: Tax calculation error",
        "branch_name": "repopilot/fix-5",
    }
    # Should safely return empty dict if no notification channels are active
    res = await notify_pr_created(state)
    assert isinstance(res, dict)
