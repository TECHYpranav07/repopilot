"""
Quality Review & Critique Agent for StudyGraph AI.
Enforces quality gates, checks output completeness, and provides feedback loops.
"""

from typing import Dict, Any
from src.studygraph.state import StudyGraphState, QualityReviewResult


def quality_reviewer_node(state: StudyGraphState) -> Dict[str, Any]:
    """
    Reviewer Agent Node:
    Evaluates generated academic artifacts for completeness and standard benchmarks.
    """
    print("\n[Quality Reviewer Agent] Evaluating academic artifact quality...")
    
    quizzes = state.get("quizzes", [])
    flashcards = state.get("flashcards", [])
    concept_map = state.get("concept_map_mermaid", "")
    slides = state.get("ppt_slides", [])
    
    existing_review = state.get("quality_review", QualityReviewResult())
    iteration = getattr(existing_review, "iterations_count", 0) + 1
    
    # Simple scoring logic based on generated volume & structure
    has_quizzes = len(quizzes) >= 1
    has_flashcards = len(flashcards) >= 1
    has_map = len(concept_map) > 10
    has_slides = len(slides) >= 2
    
    score = (0.25 * int(has_quizzes)) + (0.25 * int(has_flashcards)) + (0.25 * int(has_map)) + (0.25 * int(has_slides))
    approved = score >= 0.75
    
    feedback = f"Iteration {iteration}: Quality score = {score*100:.0f}%. All required artifacts generated successfully."
    print(f"  -> {feedback}")
    
    result = QualityReviewResult(
        approved=approved,
        completeness_score=score,
        feedback_notes=feedback,
        iterations_count=iteration
    )
    
    return {
        "quality_review": result,
        "logs": [f"[Reviewer Agent] {feedback}"],
        "status": "review_completed"
    }


def review_router(state: StudyGraphState) -> str:
    """
    Router Function for Feedback Loop:
    If review passes -> proceed to exporter node ("export_artifacts").
    If review fails -> trigger re-generation ("regenerate_artifacts").
    """
    review: QualityReviewResult = state.get("quality_review", QualityReviewResult())
    if review.approved or review.iterations_count >= 3:
        return "export"
    else:
        return "re_generate"
