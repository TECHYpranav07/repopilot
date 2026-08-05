"""
=============================================================================
LESSON 4: PARALLEL AGENT EXECUTION & SUBGRAPHS (FAN-OUT / FAN-IN)
=============================================================================
StudyGraph AI generates multiple study artifacts from lecture materials:
  - Quiz Questions (MCQs)
  - Flashcard Decks
  - Mermaid Concept Maps
  - PowerPoint Outlines

Instead of running these generators sequentially (which is slow), LangGraph
supports parallel node execution via Fan-Out / Fan-In graph edges.

In this lesson, you will learn:
1. FAN-OUT: Spawning multiple parallel worker nodes from a single parent node.
2. PARALLEL EXECUTION: Running independent agents concurrently.
3. FAN-IN (Aggregation): Merging parallel outputs into a unified state result.
=============================================================================
"""

import time
from typing import List, Annotated, TypedDict
from operator import add
from langgraph.graph import StateGraph, START, END


# =============================================================================
# STEP 1: State Schema
# =============================================================================

class ParallelStudyState(TypedDict):
    lecture_title: str
    lecture_content: str
    quizzes: Annotated[List[dict], add]        # Parallel accumulator for quizzes
    flashcards: Annotated[List[dict], add]     # Parallel accumulator for flashcards
    concept_map_mermaid: str                   # Mermaid diagram string
    presentation_slides: List[dict]            # Slide outlines
    total_execution_time_ms: float             # Benchmark time


# =============================================================================
# STEP 2: Define Worker Agents (Parallel Generators)
# =============================================================================

def parse_input_node(state: ParallelStudyState) -> dict:
    """Pre-processing node that prepares context for parallel generators."""
    print(f"\n[Parent Node: Dispatcher] Preparing content: '{state['lecture_title']}'")
    return {}


def quiz_generator_node(state: ParallelStudyState) -> dict:
    """Parallel Worker 1: Generates Multiple Choice Quizzes."""
    print("  [Worker 1: Quiz Agent] Generating MCQs...")
    content = state.get("lecture_content", "")
    
    quiz_item = {
        "question": f"What is the main topic of {state['lecture_title']}?",
        "options": ["Option A", "Option B", "Option C", "Option D"],
        "correct_answer": "Option A"
    }
    return {"quizzes": [quiz_item]}


def flashcard_generator_node(state: ParallelStudyState) -> dict:
    """Parallel Worker 2: Generates Question/Answer Flashcards."""
    print("  [Worker 2: Flashcard Agent] Generating Q&A Flashcard Deck...")
    
    cards = [
        {"front": "Key Term 1", "back": "Definition of key term 1"},
        {"front": "Key Term 2", "back": "Definition of key term 2"}
    ]
    return {"flashcards": cards}


def concept_map_generator_node(state: ParallelStudyState) -> dict:
    """Parallel Worker 3: Generates Mermaid Diagram Concept Map."""
    print("  [Worker 3: Concept Map Agent] Building Mermaid Graph Diagram...")
    
    mermaid_str = (
        "graph TD\n"
        "    A[Lecture Material] --> B[Core Concept 1]\n"
        "    A --> C[Core Concept 2]\n"
        "    B --> D[Sub-Topic A]"
    )
    return {"concept_map_mermaid": mermaid_str}


def presentation_outline_node(state: ParallelStudyState) -> dict:
    """Parallel Worker 4: Generates PowerPoint Slide Structures."""
    print("  [Worker 4: PPT Outline Agent] Structuring PowerPoint Deck...")
    
    slides = [
        {"slide": 1, "title": state["lecture_title"], "bullet_points": ["Introduction", "Objectives"]},
        {"slide": 2, "title": "Core Methodology", "bullet_points": ["Point 1", "Point 2"]}
    ]
    return {"presentation_slides": slides}


def aggregator_node(state: ParallelStudyState) -> dict:
    """Fan-In Aggregator Node: Consolidates outputs from all parallel workers."""
    print("\n[Aggregator Node: Package Builder] All parallel agents finished!")
    
    quizzes = len(state.get("quizzes", []))
    flashcards = len(state.get("flashcards", []))
    has_map = bool(state.get("concept_map_mermaid"))
    slides = len(state.get("presentation_slides", []))
    
    print(f"  -> Collected: {quizzes} Quizzes | {flashcards} Flashcards | Concept Map: {has_map} | {slides} PPT Slides")
    return {}


# =============================================================================
# STEP 3: Build Graph with Parallel Edges (Fan-Out / Fan-In)
# =============================================================================

def build_parallel_graph():
    builder = StateGraph(ParallelStudyState)
    
    # 1. Add all nodes
    builder.add_node("dispatch", parse_input_node)
    builder.add_node("gen_quiz", quiz_generator_node)
    builder.add_node("gen_flashcard", flashcard_generator_node)
    builder.add_node("gen_concept_map", concept_map_generator_node)
    builder.add_node("gen_ppt", presentation_outline_node)
    builder.add_node("aggregate", aggregator_node)
    
    # 2. Start to Dispatch
    builder.add_edge(START, "dispatch")
    
    # 3. FAN-OUT: Connect `dispatch` to ALL 4 parallel workers simultaneously!
    builder.add_edge("dispatch", "gen_quiz")
    builder.add_edge("dispatch", "gen_flashcard")
    builder.add_edge("dispatch", "gen_concept_map")
    builder.add_edge("dispatch", "gen_ppt")
    
    # 4. FAN-IN: Connect ALL 4 parallel workers to `aggregate`
    builder.add_edge("gen_quiz", "aggregate")
    builder.add_edge("gen_flashcard", "aggregate")
    builder.add_edge("gen_concept_map", "aggregate")
    builder.add_edge("gen_ppt", "aggregate")
    
    # 5. End
    builder.add_edge("aggregate", END)
    
    return builder.compile()


# =============================================================================
# STEP 4: Execution
# =============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("   STUDYGRAPH AI - LANGGRAPH LESSON 4: PARALLEL AGENT EXECUTION")
    print("=" * 70)
    
    app = build_parallel_graph()
    
    input_data = {
        "lecture_title": "Attention Is All You Need - Transformer Architecture",
        "lecture_content": "The Transformer model uses multi-head self-attention mechanisms to process sequential text parallelly...",
        "quizzes": [],
        "flashcards": [],
        "concept_map_mermaid": "",
        "presentation_slides": [],
        "total_execution_time_ms": 0.0
    }
    
    t0 = time.time()
    result = app.invoke(input_data)
    t1 = time.time()
    
    elapsed = (t1 - t0) * 1000
    
    print("\n" + "=" * 70)
    print("   GENERATED STUDY PACK RESULTS")
    print("=" * 70)
    print(f"Execution Time      : {elapsed:.2f} ms")
    print(f"Quiz Questions      : {result['quizzes']}")
    print(f"Flashcards Deck     : {result['flashcards']}")
    print(f"PowerPoint Slides   : {len(result['presentation_slides'])} slides generated")
    print("\nConcept Map (Mermaid):")
    print(result['concept_map_mermaid'])
    print("=" * 70)
