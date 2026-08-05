"""
=============================================================================
LESSON 2: CONDITIONAL EDGES & ROUTING LOGIC
=============================================================================
In real-world applications like StudyGraph AI, workflows are not always linear!
Different document inputs (e.g. video transcripts, PDFs, quick notes) require
specialized processing routes.

In this lesson, you will learn:
1. ROUTER FUNCTIONS: Inspect state and decide which path to take.
2. CONDITIONAL EDGES (`add_conditional_edges`): Connect nodes dynamically based on router output.
3. BRANCHING & MERGING: Execute specialized branch nodes and converge back into unified review.
=============================================================================
"""

from typing import List, TypedDict, Literal
from langgraph.graph import StateGraph, START, END


# =============================================================================
# STEP 1: Define Graph State Schema
# =============================================================================
# We add `document_type` and `processing_path` to track dynamic routing.

class AcademicDocumentState(TypedDict):
    content: str
    document_type: str        # Expected values: "pdf", "video_transcript", "quick_notes"
    subject: str
    processed_summary: str
    study_items: List[str]
    processing_path: str       # Records the exact node route taken


# =============================================================================
# STEP 2: Define Branch Node Functions
# =============================================================================

def classify_input_node(state: AcademicDocumentState) -> dict:
    """Node 0: Validates input and logs incoming document metadata."""
    print("\n[Node 0: Classifier] Inspecting incoming document...")
    doc_type = state.get("document_type", "quick_notes").lower()
    print(f"  -> Document type detected: '{doc_type}'")
    return {"document_type": doc_type}


def process_pdf_node(state: AcademicDocumentState) -> dict:
    """Branch Node A: Optimized for structured textbook/PDF text."""
    print("\n[Branch A: PDF Handler] Processing structured PDF sections & citations...")
    content = state.get("content", "")
    summary = f"[PDF Report] Analyzed structured pages. Core text: '{content[:80]}...'"
    study_items = ["Chapter Outline", "Key Definitions", "Section Exercises"]
    
    return {
        "processed_summary": summary,
        "study_items": study_items,
        "processing_path": "Classify -> PDF Handler"
    }


def process_transcript_node(state: AcademicDocumentState) -> dict:
    """Branch Node B: Optimized for video lecture transcripts (timestamps, spoken text)."""
    print("\n[Branch B: Video Transcript Handler] Extracting timestamps & speaker keypoints...")
    content = state.get("content", "")
    summary = f"[Video Summary] Timestamped lecture keypoints: '{content[:80]}...'"
    study_items = ["00:00 Intro", "05:30 Core Mechanism", "12:45 Summary & Q&A"]
    
    return {
        "processed_summary": summary,
        "study_items": study_items,
        "processing_path": "Classify -> Transcript Handler"
    }


def process_notes_node(state: AcademicDocumentState) -> dict:
    """Branch Node C: Optimized for bulleted / informal handwritten notes."""
    print("\n[Branch C: Quick Notes Handler] Cleaning bulleted lecture scratchpad...")
    content = state.get("content", "")
    summary = f"[Notes Summary] Expanded bulleted notes: '{content[:80]}...'"
    study_items = ["Flashcard Deck", "Quick Revision Sheet"]
    
    return {
        "processed_summary": summary,
        "study_items": study_items,
        "processing_path": "Classify -> Quick Notes Handler"
    }


def process_audio_node(state: AcademicDocumentState) -> dict:
    """Branch Node D: Optimized for audio recordings and podcast transcripts."""
    print("\n[Branch D: Audio Handler] Processing spoken dialogue and acoustic notes...")
    content = state.get("content", "")
    summary = f"[Audio Summary] Transcribed spoken audio lecture: '{content[:80]}...'"
    study_items = ["Podcast Episode Notes", "Key Discussion Points", "Audio Timestamps"]
    
    return {
        "processed_summary": summary,
        "study_items": study_items,
        "processing_path": "Classify -> Audio Handler"
    }


def unified_review_node(state: AcademicDocumentState) -> dict:
    """Consolidation Node: Accepts output from any branch and runs quality check."""
    print("\n[Consolidation Node: Quality Review] Consolidating generated study deck...")
    items = state.get("study_items", [])
    path = state.get("processing_path", "") + " -> Quality Review"
    
    print(f"  -> Workflow path completed: {path}")
    print(f"  -> Generated {len(items)} study modules: {items}")
    
    return {"processing_path": path}


# =============================================================================
# STEP 3: Define Router Function & Conditional Edge
# =============================================================================

def route_document(state: AcademicDocumentState) -> Literal["handle_pdf", "handle_transcript", "handle_notes", "handle_audio"]:
    """
    Router Function:
    Inspects `state["document_type"]` and returns the exact target node name string.
    The string returned MUST match one of the keys in the router mapping dictionary or destination node names.
    """
    doc_type = state.get("document_type", "quick_notes")
    
    if doc_type == "pdf":
        return "handle_pdf"
    elif doc_type == "video_transcript":
        return "handle_transcript"
    elif doc_type == "audio":
        return "handle_audio"
    else:
        return "handle_notes"


# =============================================================================
# STEP 4: Assemble Graph with Conditional Edges
# =============================================================================

def build_routed_study_graph():
    builder = StateGraph(AcademicDocumentState)
    
    # 1. Add all nodes
    builder.add_node("classify", classify_input_node)
    builder.add_node("handle_pdf", process_pdf_node)
    builder.add_node("handle_transcript", process_transcript_node)
    builder.add_node("handle_notes", process_notes_node)
    builder.add_node("handle_audio", process_audio_node)
    builder.add_node("quality_review", unified_review_node)
    
    # 2. Connect START to Classifier
    builder.add_edge(START, "classify")
    
    # 3. Add CONDITIONAL EDGES from `classify` using `route_document`
    # builder.add_conditional_edges(source_node, router_function, path_map)
    builder.add_conditional_edges(
        "classify",
        route_document,
        {
            "handle_pdf": "handle_pdf",
            "handle_transcript": "handle_transcript",
            "handle_notes": "handle_notes",
            "handle_audio": "handle_audio"
        }
    )
    
    # 4. Connect all branch nodes to the unified review node
    builder.add_edge("handle_pdf", "quality_review")
    builder.add_edge("handle_transcript", "quality_review")
    builder.add_edge("handle_notes", "quality_review")
    builder.add_edge("handle_audio", "quality_review")
    
    # 5. Connect review node to END
    builder.add_edge("quality_review", END)
    
    return builder.compile()


# =============================================================================
# STEP 5: Test Multiple Workflow Paths
# =============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("   STUDYGRAPH AI - LANGGRAPH LESSON 2: CONDITIONAL ROUTING")
    print("=" * 70)
    
    app = build_routed_study_graph()
    
    # Test Case 1: Video Transcript Document
    print("\n--- TEST CASE 1: Video Transcript Processing ---")
    res1 = app.invoke({
        "content": "Welcome to lecture 4 on Transformer Architectures. Today we discuss self-attention mechanism...",
        "document_type": "video_transcript",
        "subject": "Deep Learning",
        "processed_summary": "",
        "study_items": [],
        "processing_path": ""
    })
    print(f"Final Path: {res1['processing_path']}")
    
    # Test Case 2: PDF Document
    print("\n--- TEST CASE 2: Structured PDF Document ---")
    res2 = app.invoke({
        "content": "Chapter 3: Graph Neural Networks. Node embeddings aggregate messages from local neighborhoods...",
        "document_type": "pdf",
        "subject": "Graph Mining",
        "processed_summary": "",
        "study_items": [],
        "processing_path": ""
    })
    print(f"Final Path: {res2['processing_path']}")
    
    # Test Case 3: Audio Podcast Document
    print("\n--- TEST CASE 3: Audio Recording Document ---")
    res3 = app.invoke({
        "content": "Welcome to episode 12 of AI Deep Dive. Today we discuss Reinforcement Learning from Human Feedback...",
        "document_type": "audio",
        "subject": "RLHF & Fine-Tuning",
        "processed_summary": "",
        "study_items": [],
        "processing_path": ""
    })
    print(f"Final Path: {res3['processing_path']}")
    
    print("\n" + "=" * 70)
    print("   LESSON 2 COMPLETED SUCCESSFULLY!")
    print("=" * 70)
