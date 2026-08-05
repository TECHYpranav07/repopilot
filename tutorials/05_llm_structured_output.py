"""
=============================================================================
LESSON 5: LLM INTEGRATION & STRUCTURED OUTPUTS WITH PYDANTIC
=============================================================================
Up to now, our nodes have used rule-based Python functions. Now we upgrade
our LangGraph nodes to invoke Real Large Language Models (LLMs) with Structured Outputs!

In this lesson, you will learn:
1. LLM CALLS IN NODES: Invoking ChatOpenAI / ChatGoogleGenerativeAI inside node functions.
2. STRUCTURED OUTPUTS (`with_structured_output`): Forcing LLMs to respond in strict Pydantic models.
3. PROMPT PIPELINES: Passing graph state context into LLM prompt templates.
=============================================================================
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from typing import List, TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from src.studygraph.config import get_llm


# =============================================================================
# STEP 1: Define Target Pydantic Schema for LLM Output
# =============================================================================
# We want the LLM to output a list of structured academic flashcards.

class FlashcardItem(BaseModel):
    concept: str = Field(description="The key academic concept or term")
    front_question: str = Field(description="Active recall question for the front of the flashcard")
    back_answer: str = Field(description="Clear, concise explanation for the back of the flashcard")
    difficulty: str = Field(description="Difficulty level: Easy, Medium, or Hard")


class FlashcardDeckSchema(BaseModel):
    deck_title: str = Field(description="Title of the flashcard deck")
    flashcards: List[FlashcardItem] = Field(description="List of 3-5 generated flashcards")


# =============================================================================
# STEP 2: Define Graph State
# =============================================================================

class LLMStudyState(TypedDict):
    raw_document: str
    subject: str
    generated_deck: dict
    status: str


# =============================================================================
# STEP 3: Define LLM Node Function
# =============================================================================

def llm_flashcard_generator_node(state: LLMStudyState) -> dict:
    """
    LLM Node: Generates structured flashcards from raw document content.
    """
    print("\n[LLM Node: Flashcard Generator] Invoking LLM for structured card deck...")
    
    doc = state.get("raw_document", "")
    subject = state.get("subject", "General Science")
    
    # 1. Obtain LLM instance
    llm = get_llm()
    
    if llm is not None:
        try:
            # 2. Bind structured output schema to LLM
            structured_llm = llm.with_structured_output(FlashcardDeckSchema)
            
            prompt = (
                f"You are an expert academic tutor in {subject}.\n"
                f"Analyze the following lecture material and generate a high-quality study flashcard deck:\n\n"
                f"--- DOCUMENT START ---\n{doc}\n--- DOCUMENT END ---"
            )
            
            # 3. Invoke structured LLM
            result: FlashcardDeckSchema = structured_llm.invoke(prompt)
            print("  -> LLM generated structured output successfully!")
            
            return {
                "generated_deck": result.model_dump(),
                "status": "llm_generated_success"
            }
        except Exception as e:
            print(f"  -> LLM call failed with error: {e}. Reverting to fallback.")
            
    # Fallback mode if no API key is configured
    print("  -> [Mock Fallback] Generating sample structured deck...")
    fallback_deck = FlashcardDeckSchema(
        deck_title=f"Study Deck: {subject}",
        flashcards=[
            FlashcardItem(
                concept="Self-Attention",
                front_question="What is the core mechanism of Self-Attention?",
                back_answer="Computes pairwise token relationships using Query, Key, and Value matrices.",
                difficulty="Medium"
            ),
            FlashcardItem(
                concept="Positional Encoding",
                front_question="Why is Positional Encoding necessary in Transformers?",
                back_answer="Because Transformers process all tokens in parallel and lack inherent sequence order.",
                difficulty="Easy"
            )
        ]
    )
    
    return {
        "generated_deck": fallback_deck.model_dump(),
        "status": "fallback_generated"
    }


# =============================================================================
# STEP 4: Build & Run Graph
# =============================================================================

def build_llm_graph():
    builder = StateGraph(LLMStudyState)
    builder.add_node("llm_flashcards", llm_flashcard_generator_node)
    builder.add_edge(START, "llm_flashcards")
    builder.add_edge("llm_flashcards", END)
    return builder.compile()


if __name__ == "__main__":
    print("=" * 70)
    print("   STUDYGRAPH AI - LANGGRAPH LESSON 5: LLM INTEGRATION & STRUCTURED OUTPUTS")
    print("=" * 70)
    
    app = build_llm_graph()
    
    sample_text = """
    In deep learning, Multi-Head Attention allows the model to jointly attend to information 
    from different representation subspaces at different positions. 
    Unlike RNNs, attention operates across the full sequence simultaneously.
    """
    
    output_state = app.invoke({
        "raw_document": sample_text,
        "subject": "Deep Learning / Transformer Architecture",
        "generated_deck": {},
        "status": "initialized"
    })
    
    print("\n" + "=" * 70)
    print("   FINAL LLM GENERATED FLASHCARD DECK")
    print("=" * 70)
    deck = output_state["generated_deck"]
    print(f"Deck Title: {deck.get('deck_title')}\n")
    for card in deck.get("flashcards", []):
        print(f"  - [{card['concept']}] ({card['difficulty']})")
        print(f"     Front : {card['front_question']}")
        print(f"     Back  : {card['back_answer']}\n")
    print("=" * 70)
