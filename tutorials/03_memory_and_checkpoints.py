"""
=============================================================================
LESSON 3: MEMORY, CHECKPOINTING & STATE ACCUMULATORS
=============================================================================
In multi-agent systems, agents must remember past interactions, maintain session state,
and allow user review/edits across multiple turns.

In this lesson, you will learn:
1. STATE ACCUMULATORS (`Annotated[list, add]`): Appending data to lists instead of overwriting.
2. CHECKPOINTERS (`MemorySaver`): Saving graph state at every step under a `thread_id`.
3. MULTI-TURN PERSISTENCE: ResUming conversations or study sessions across multiple executions.
4. STATE INSPECTION (`get_state`): Viewing historical graph state for debugging or user review.
=============================================================================
"""

from typing import List, Annotated, TypedDict
from operator import add
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver


# =============================================================================
# STEP 1: Define State with Reducers (Accumulators)
# =============================================================================
# Standard TypedDict overwrites values on return.
# `Annotated[List[str], add]` tells LangGraph to APPEND new items to existing list!

class StudySessionState(TypedDict):
    topic: str
    messages: Annotated[List[str], add]       # Appends log messages / agent chat history
    generated_questions: Annotated[List[str], add]  # Accumulates questions generated across turns
    review_approved: bool


# =============================================================================
# STEP 2: Define Agent Nodes
# =============================================================================

def quiz_generator_agent(state: StudySessionState) -> dict:
    """Agent Node: Generates a new quiz question based on current topic."""
    topic = state.get("topic", "General")
    question_count = len(state.get("generated_questions", [])) + 1
    
    new_question = f"Q{question_count}: What is the primary function of {topic}?"
    log_msg = f"[Quiz Agent] Created question #{question_count}"
    
    print(f"\n  -> {log_msg}")
    
    # Returning a list to an `Annotated[List, add]` field APPENDS to the existing state list!
    return {
        "generated_questions": [new_question],
        "messages": [log_msg]
    }


def human_review_node(state: StudySessionState) -> dict:
    """Review Node: Validates accumulator state."""
    questions = state.get("generated_questions", [])
    print(f"\n[Review Node] Current Question Bank ({len(questions)} items):")
    for q in questions:
        print(f"   • {q}")
        
    return {
        "messages": [f"[Review] Validated {len(questions)} active questions."],
        "review_approved": True
    }


# =============================================================================
# STEP 3: Build Graph with Checkpointer Memory
# =============================================================================

def build_persistent_graph():
    builder = StateGraph(StudySessionState)
    
    builder.add_node("generate_quiz", quiz_generator_agent)
    builder.add_node("review", human_review_node)
    
    builder.add_edge(START, "generate_quiz")
    builder.add_edge("generate_quiz", "review")
    builder.add_edge("review", END)
    
    # Create in-memory checkpointer memory saver
    checkpointer = MemorySaver()
    
    # Compile graph with checkpointer
    app = builder.compile(checkpointer=checkpointer)
    return app


# =============================================================================
# STEP 4: Run Multi-Turn Persistent Session
# =============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("   STUDYGRAPH AI - LANGGRAPH LESSON 3: CHECKPOINTING & MEMORY")
    print("=" * 70)
    
    app = build_persistent_graph()
    
    # Define session configuration with thread_id
    # All graph invocations with the same thread_id share the exact same checkpoint memory!
    config = {"configurable": {"thread_id": "student_session_101"}}
    
    # --- Turn 1: Generate initial quiz question ---
    print("\n--- TURN 1: Initializing Study Session ---")
    initial_input = {
        "topic": "LangGraph Checkpointers",
        "messages": ["Session started"],
        "generated_questions": [],
        "review_approved": False
    }
    
    state_turn_1 = app.invoke(initial_input, config=config)
    
    # --- Turn 2: Re-invoke graph on SAME thread_id ---
    print("\n--- TURN 2: Requesting Additional Question (Same Thread ID) ---")
    # Notice we pass partial updates or empty dict input — state is preserved from Turn 1!
    state_turn_2 = app.invoke({"topic": "LangGraph Checkpointers"}, config=config)
    
    # --- Turn 3: Inspect Checkpoint Memory directly ---
    print("\n--- TURN 3: Inspecting Current Checkpoint State via get_state() ---")
    current_snapshot = app.get_state(config)
    
    print(f"Current Thread ID   : {config['configurable']['thread_id']}")
    print(f"Next Node Execution : {current_snapshot.next}")
    print("\nAccumulated Session History:")
    for msg in current_snapshot.values["messages"]:
        print(f"  - {msg}")
        
    print("\nAccumulated Question Deck:")
    for q in current_snapshot.values["generated_questions"]:
        print(f"  - {q}")
        
    # --- Turn 4: New Session with a DIFFERENT Thread ID ---
    print("\n--- TURN 4: Initializing New Session for Student B (Different Thread ID) ---")
    config_b = {"configurable": {"thread_id": "student_session_999"}}
    res_b = app.invoke({
        "topic": "Vector Embeddings & RAG",
        "messages": ["Session B started"],
        "generated_questions": [],
        "review_approved": False
    }, config=config_b)
    
    snapshot_b = app.get_state(config_b)
    print(f"New Thread ID       : {config_b['configurable']['thread_id']}")
    print(f"Isolated Question   : {snapshot_b.values['generated_questions']}")
    print(f"Question Count      : {len(snapshot_b.values['generated_questions'])} (Not affected by session 101!)")
    
    print("\n" + "=" * 70)
    print("   LESSON 3 COMPLETED SUCCESSFULLY!")
    print("=" * 70)
