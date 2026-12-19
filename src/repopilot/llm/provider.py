"""
Pluggable LLM provider factory.
Provides a flexible abstraction to swap between OpenAI, Anthropic, Google,
Copilot (free GPT-4o via GitHub), or local models.
"""

import logging
import subprocess
import time
import threading
from typing import Any, Optional

import httpx

from repopilot.config import settings

logger = logging.getLogger("repopilot.llm.provider")

# ---------------------------------------------------------------------------
# GitHub Copilot Token Exchange
# ---------------------------------------------------------------------------
# Copilot tokens expire after ~30 minutes. We cache the token and auto-refresh.

_copilot_cache: dict = {
    "token": None,
    "expires_at": 0.0,
}
_copilot_lock = threading.Lock()

COPILOT_TOKEN_URL = "https://api.github.com/copilot_internal/v2/token"
COPILOT_BASE_URL = "https://api.githubcopilot.com"
COPILOT_HEADERS = {
    "Copilot-Integration-Id": "vscode-chat",
    "Editor-Version": "vscode/1.99.0",
    "Editor-Plugin-Version": "copilot-chat/0.24.0",
}


def _get_gh_token() -> str:
    """Get the GitHub OAuth token from the `gh` CLI."""
    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        token = result.stdout.strip()
        if result.returncode == 0 and token:
            return token
    except FileNotFoundError:
        logger.warning("GitHub CLI (gh) not found on PATH")
    except Exception as e:
        logger.warning("Failed to get gh auth token: %s", e)

    # Fallback: use GITHUB_PERSONAL_ACCESS_TOKEN from .env
    if settings.github_token:
        logger.info("Using GITHUB_PERSONAL_ACCESS_TOKEN as fallback")
        return settings.github_token

    raise RuntimeError(
        "Cannot obtain GitHub token. Install GitHub CLI (`gh`) and run "
        "`gh auth login`, or set GITHUB_PERSONAL_ACCESS_TOKEN in .env"
    )


def _exchange_copilot_token(gh_token: str) -> tuple[str, float]:
    """
    Exchange a GitHub OAuth token for a short-lived Copilot session token.
    Returns (copilot_token, expiry_timestamp).
    """
    try:
        resp = httpx.get(
            COPILOT_TOKEN_URL,
            headers={
                "Authorization": f"token {gh_token}",
                "Accept": "application/json",
                "User-Agent": "RepoPilot/1.0",
            },
            timeout=10.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            token = data.get("token", "")
            # Token expires_at is a Unix timestamp
            expires_at = float(data.get("expires_at", time.time() + 1500))
            if token:
                logger.info("Copilot token exchange successful (expires in %ds)",
                            int(expires_at - time.time()))
                return token, expires_at
        logger.warning("Copilot token exchange returned %d — falling back to raw token",
                        resp.status_code)
    except Exception as e:
        logger.warning("Copilot token exchange failed: %s — falling back to raw token", e)

    # Fallback: use raw GitHub token directly (Hermes shows this still works)
    return gh_token, time.time() + 1800


def _get_copilot_token() -> str:
    """Get a valid Copilot API token, refreshing if expired."""
    with _copilot_lock:
        now = time.time()
        # Refresh 60 seconds before actual expiry
        if _copilot_cache["token"] and _copilot_cache["expires_at"] > (now + 60):
            return _copilot_cache["token"]

        gh_token = _get_gh_token()
        copilot_token, expires_at = _exchange_copilot_token(gh_token)
        _copilot_cache["token"] = copilot_token
        _copilot_cache["expires_at"] = expires_at
        return copilot_token


# ---------------------------------------------------------------------------
# Provider Factory
# ---------------------------------------------------------------------------

def get_llm(
    provider: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
) -> Any:
    """
    Factory function returning a LangChain-compatible ChatModel instance.

    Args:
        provider: LLM provider name (openai, anthropic, google, copilot). Defaults to config.
        model: Model identifier. Defaults to config.
        temperature: Generation temperature. Defaults to config.

    Returns:
        BaseChatModel: Configured chat model instance.
    """
    active_provider = provider or settings.llm_provider
    active_model = model or settings.llm_model
    active_temp = temperature if temperature is not None else settings.llm_temperature

    if active_provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=active_model,
            temperature=active_temp,
            api_key=settings.openai_api_key,
        )
    elif active_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=active_model,
            temperature=active_temp,
            api_key=settings.anthropic_api_key,
        )
    elif active_provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=active_model,
            temperature=active_temp,
            google_api_key=settings.google_api_key,
        )
    elif active_provider == "copilot":
        from langchain_openai import ChatOpenAI
        token = _get_copilot_token()
        return ChatOpenAI(
            model=active_model,
            temperature=active_temp,
            base_url=COPILOT_BASE_URL,
            api_key=token,
            default_headers=COPILOT_HEADERS,
        )
    else:
        raise ValueError(f"Unsupported LLM provider: {active_provider}")
