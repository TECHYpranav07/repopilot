"""
Main Compiled StudyGraph AI Multi-Agent Workflow Engine.
"""

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from src.studygraph.state import StudyGraphState
from src.studygraph.agents.ingestion import ingest_document_node
from src.studygraph.agents.generators import (
    quiz_generator_node,
    flashcard_generator_node,
    concept_map_generator_node,
    study_plan_generator_node,
    presentation_outline_node,
    report_outline_node
)
from src.studygraph.agents.reviewer import quality_reviewer_node, review_router
from src.studygraph.agents.exporter import export_artifacts_node


def build_studygraph_workflow():
    """
    Constructs and compiles the complete StudyGraph AI multi-agent graph.
    """
    builder = StateGraph(StudyGraphState)
    
    # 1. Add all Agent Nodes
    builder.add_node("ingest", ingest_document_node)
    
    # Parallel Generators
    builder.add_node("gen_quiz", quiz_generator_node)
    builder.add_node("gen_flashcard", flashcard_generator_node)
    builder.add_node("gen_concept_map", concept_map_generator_node)
    builder.add_node("gen_study_plan", study_plan_generator_node)
    builder.add_node("gen_ppt", presentation_outline_node)
    builder.add_node("gen_report", report_outline_node)
    
    # Quality Review & Exporter
    builder.add_node("quality_reviewer", quality_reviewer_node)
    builder.add_node("export", export_artifacts_node)
    
    # 2. Sequential Edge: START -> Ingestion
    builder.add_edge(START, "ingest")
    
    # 3. FAN-OUT: Ingestion -> Parallel Content Generators
    builder.add_edge("ingest", "gen_quiz")
    builder.add_edge("ingest", "gen_flashcard")
    builder.add_edge("ingest", "gen_concept_map")
    builder.add_edge("ingest", "gen_study_plan")
    builder.add_edge("ingest", "gen_ppt")
    builder.add_edge("ingest", "gen_report")
    
    # 4. FAN-IN: Parallel Content Generators -> Quality Reviewer
    builder.add_edge("gen_quiz", "quality_reviewer")
    builder.add_edge("gen_flashcard", "quality_reviewer")
    builder.add_edge("gen_concept_map", "quality_reviewer")
    builder.add_edge("gen_study_plan", "quality_reviewer")
    builder.add_edge("gen_ppt", "quality_reviewer")
    builder.add_edge("gen_report", "quality_reviewer")
    
    # 5. CONDITIONAL ROUTING: Quality Reviewer -> Export or Re-generate
    builder.add_conditional_edges(
        "quality_reviewer",
        review_router,
        {
            "export": "export",
            "re_generate": "gen_quiz"
        }
    )
    
    # 6. Exporter -> END
    builder.add_edge("export", END)
    
    # 7. Compile graph with memory saver checkpointer
    checkpointer = MemorySaver()
    app = builder.compile(checkpointer=checkpointer)
    
    return app
