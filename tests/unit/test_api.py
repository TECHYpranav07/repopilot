"""
Unit tests for FastAPI endpoints.
"""

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from repopilot.api.app import create_app

client = TestClient(create_app())


def test_health_endpoint():
    """Verify GET /health returns ok."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "RepoPilot"}


@patch("repopilot.api.routes.run_investigation", new_callable=AsyncMock)
def test_investigate_endpoint(mock_run_investigation):
    """Verify POST /investigate endpoint executes workflow and returns response."""
    mock_run_investigation.return_value = {
        "repository": "octocat/Hello-World",
        "issue_number": 1,
        "status": "completed",
        "issue_title": "Sample Issue",
        "relevant_files": ["README.md"],
        "investigation_summary": "Sample summary",
        "suggested_fix": "Sample fix",
        "errors": [],
    }

    payload = {"repository": "octocat/Hello-World", "issue_number": 1}
    response = client.post("/investigate", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert data["repository"] == "octocat/Hello-World"
    assert data["issue_number"] == 1
    assert data["status"] == "completed"
    assert "README.md" in data["relevant_files"]
