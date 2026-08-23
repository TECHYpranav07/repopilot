"""
Pytest configuration and shared fixtures for RepoPilot tests.
"""

import pytest
from repopilot.config import Settings
from repopilot.agent.state import AgentState


@pytest.fixture
def sample_agent_state() -> AgentState:
    """Fixture providing a mock agent state dictionary."""
    return {
        "repository": "test-org/sample-repo",
        "repo_owner": "test-org",
        "repo_name": "sample-repo",
        "issue_number": 42,
        "issue_title": "Fix ZeroDivisionError in calculation module",
        "issue_description": "When denominator is zero, function crashes instead of returning default.",
        "extracted_keywords": ["ZeroDivisionError", "calculation"],
        "relevant_files": ["src/math_calc.py"],
        "file_contents": {"src/math_calc.py": "def divide(a, b): return a / b"},
        "investigation_summary": "Missing zero division check on line 1.",
        "suggested_fix": "Add guard clause to check if b == 0.",
        "status": "initialized",
        "errors": [],
    }


@pytest.fixture
def custom_settings() -> Settings:
    """Fixture providing test application settings."""
    return Settings(
        llm_provider="openai",
        llm_model="gpt-4o",
        max_debug_retries=3,
        api_port=8000,
    )
