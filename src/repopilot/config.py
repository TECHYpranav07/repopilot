"""
Configuration settings for RepoPilot using Pydantic Settings.
"""

import os
from typing import Literal, Optional
from pydantic import Field, AliasChoices
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM Settings
    llm_provider: Literal["openai", "anthropic", "google", "ollama", "copilot"] = Field(
        default="copilot",
        description="LLM provider name (openai, anthropic, google, ollama, copilot)",
    )
    llm_model: str = Field(
        default="gpt-4o",
        description="Model identifier to use",
    )
    llm_temperature: float = Field(
        default=0.0,
        description="Sampling temperature for LLM generation",
    )

    # API Keys
    openai_api_key: Optional[str] = Field(default=None, description="OpenAI API Key")
    anthropic_api_key: Optional[str] = Field(default=None, description="Anthropic API Key")
    google_api_key: Optional[str] = Field(default=None, description="Google Gemini API Key")

    # GitHub Integration
    github_token: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GITHUB_TOKEN", "GITHUB_PERSONAL_ACCESS_TOKEN"),
        description="GitHub Personal Access Token for API interactions",
    )
    github_default_owner: Optional[str] = Field(
        default=None,
        description="Default GitHub repository owner/organization",
    )
    github_default_repo: Optional[str] = Field(
        default=None,
        description="Default GitHub repository name",
    )

    # Notification & Chat Integrations
    slack_bot_token: Optional[str] = Field(
        default=None,
        description="Slack Bot User OAuth Token for Slack MCP Server (xoxb-...)",
    )
    slack_team_id: Optional[str] = Field(
        default=None,
        description="Slack Workspace Team ID (T...)",
    )
    slack_channel_id: Optional[str] = Field(
        default=None,
        description="Default Slack Channel ID to post notifications",
    )
    slack_webhook_url: Optional[str] = Field(
        default=None,
        description="Slack Incoming Webhook URL",
    )
    discord_webhook_url: Optional[str] = Field(
        default=None,
        description="Discord Channel Incoming Webhook URL",
    )
    telegram_bot_token: Optional[str] = Field(
        default=None,
        description="Telegram Bot API Token",
    )
    telegram_chat_id: Optional[str] = Field(
        default=None,
        description="Telegram Chat/Channel ID",
    )

    # Server Settings
    api_host: str = Field(default="0.0.0.0", description="FastAPI host")
    api_port: int = Field(default=8000, description="FastAPI port")
    debug: bool = Field(default=False, description="Enable debug mode")

    # Agent Execution Controls
    max_debug_retries: int = Field(
        default=3,
        description="Maximum test failure retry attempts",
    )
    workspace_dir: str = Field(
        default="./workspaces",
        description="Root directory for repository sandboxes",
    )

    @property
    def github_personal_access_token(self) -> Optional[str]:
        return self.github_token


# Global settings singleton instance
settings = Settings()
