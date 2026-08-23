"""
REST API routes for RepoPilot.
"""

from typing import List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from repopilot.agent.workflow import run_investigation

router = APIRouter()


class InvestigateRequest(BaseModel):
    """Payload to trigger an issue investigation."""
    repository: str = Field(
        ...,
        description="Target GitHub repository as 'owner/repo'",
        json_schema_extra={"example": "octocat/Hello-World"},
    )
    issue_number: int = Field(
        ...,
        description="GitHub issue number to investigate",
        json_schema_extra={"example": 1},
    )


class InvestigateResponse(BaseModel):
    """Structured result returned from the LangGraph investigation workflow."""
    repository: str
    issue_number: int
    status: str
    issue_title: Optional[str] = None
    relevant_files: List[str] = Field(default_factory=list)
    investigation_summary: Optional[str] = None
    suggested_fix: Optional[str] = None
    errors: List[str] = Field(default_factory=list)


@router.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "RepoPilot"}


@router.post("/investigate", response_model=InvestigateResponse, tags=["Investigation"])
async def investigate_issue(payload: InvestigateRequest):
    """
    Runs the LangGraph read-only investigation workflow on a GitHub issue.
    """
    try:
        result = await run_investigation(
            repository=payload.repository,
            issue_number=payload.issue_number,
        )
        return InvestigateResponse(
            repository=payload.repository,
            issue_number=payload.issue_number,
            status=result.get("status", "completed"),
            issue_title=result.get("issue_title"),
            relevant_files=result.get("relevant_files", []),
            investigation_summary=result.get("investigation_summary"),
            suggested_fix=result.get("suggested_fix"),
            errors=result.get("errors", []),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Investigation workflow failed: {str(e)}",
        )
