"""
State Schema for StudyGraph AI Multi-Agent Academic Workspace.
"""

from typing import List, Dict, Any, Optional, Annotated
from operator import add
from pydantic import BaseModel, Field
from typing_extensions import TypedDict


class DocumentMetadata(BaseModel):
    title: str = Field(default="Academic Document")
    subject: str = Field(default="General Science")
    source_type: str = Field(default="pdf")  # pdf, video_transcript, lecture_notes
    word_count: int = 0
    pages_or_duration: str = "N/A"


class QuizQuestion(BaseModel):
    id: int
    question: str
    options: List[str]
    correct_answer: str
    explanation: str
    citation_source: str


class Flashcard(BaseModel):
    id: int
    topic: str
    front_prompt: str
    back_answer: str
    difficulty: str = "Medium"


class StudyPlanItem(BaseModel):
    day: int
    focus_topic: str
    task_type: str
    recommended_duration_mins: int


class QualityReviewResult(BaseModel):
    approved: bool = True
    completeness_score: float = 1.0  # 0.0 to 1.0
    feedback_notes: str = "Quality check passed."
    iterations_count: int = 0


class StudyGraphState(TypedDict):
    """
    Main State dictionary passed across nodes in the StudyGraph AI workflow.
    """
    # Raw Input & Parsing
    raw_content: str
    metadata: DocumentMetadata
    
    # Processed Context
    chunks: List[str]
    key_concepts: List[str]
    executive_summary: str
    
    # Generated Academic Artifacts (Parallel Workers)
    quizzes: Annotated[List[Dict[str, Any]], add]
    flashcards: Annotated[List[Dict[str, Any]], add]
    concept_map_mermaid: str
    study_plan: List[Dict[str, Any]]
    ppt_slides: List[Dict[str, Any]]
    docx_sections: List[Dict[str, Any]]
    
    # Quality Review & Critique Loop
    quality_review: QualityReviewResult
    logs: Annotated[List[str], add]
    status: str
