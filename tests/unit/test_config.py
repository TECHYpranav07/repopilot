"""
Tests for configuration loading and validation.
"""

from repopilot.config import Settings


def test_default_settings():
    """Verify that default settings instantiate with expected defaults."""
    settings = Settings()
    assert settings.llm_provider in ["openai", "anthropic", "google", "ollama"]
    assert settings.api_port == 8000
    assert settings.max_debug_retries == 3


def test_custom_settings():
    """Verify custom settings values override defaults."""
    settings = Settings(
        llm_provider="anthropic",
        llm_model="claude-3-5-sonnet-20241022",
        max_debug_retries=5,
    )
    assert settings.llm_provider == "anthropic"
    assert settings.llm_model == "claude-3-5-sonnet-20241022"
    assert settings.max_debug_retries == 5
