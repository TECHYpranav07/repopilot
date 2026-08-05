"""
Interactive CLI Entry Point for StudyGraph AI - Multi-Agent Academic Workspace.
Allows users to paste lecture text, provide a document file path, or run sample inputs.
"""

import sys
import os
import time
from src.studygraph.graph import build_studygraph_workflow
from src.studygraph.state import DocumentMetadata, QualityReviewResult


def get_user_input():
    """
    Interactively prompts the user for input material or reads from a file argument.
    """
    print("\n" + "=" * 75)
    print("   STUDYGRAPH AI - INPUT SELECTION")
    print("=" * 75)
    
    # 1. Check if user passed a file path as command line argument (e.g. python main.py my_notes.txt)
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        file_path = sys.argv[1]
        print(f"📄 Reading document from file argument: '{file_path}'")
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        title = os.path.basename(file_path).rsplit(".", 1)[0].replace("_", " ").title()
        subject = "Academic Document"
        return content, title, subject
        
    print("How would you like to provide your study material?")
    print("  [1] Paste raw lecture text / notes directly into the terminal")
    print("  [2] Provide a filepath to a .txt or .md file")
    print("  [3] Run with sample default Transformer Lecture")
    
    choice = input("\nEnter choice (1, 2, or 3) [Default = 3]: ").strip()
    
    if choice == "1":
        print("\n--- Paste your lecture notes / text below (Press ENTER twice when done): ---")
        lines = []
        while True:
            try:
                line = input()
                if not line and lines and not lines[-1]:
                    break
                lines.append(line)
            except EOFError:
                break
        content = "\n".join(lines).strip()
        title = input("\nEnter Document Title (e.g. Quantum Physics Lecture 1): ").strip() or "Custom Lecture Notes"
        subject = input("Enter Subject (e.g. Physics, Biology, CS): ").strip() or "General Academic"
        return content, title, subject
        
    elif choice == "2":
        path = input("\nEnter full or relative file path (e.g. samples/sample_notes.txt): ").strip()
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            title = os.path.basename(path).rsplit(".", 1)[0].replace("_", " ").title()
            subject = input("Enter Subject: ").strip() or "General Academic"
            return content, title, subject
        else:
            print(f"❌ File '{path}' not found. Falling back to sample material.")
            
    # Choice 3 / Default Fallback
    sample_text = """
    Deep Learning & Attention Mechanisms (Lecture 08)
    
    The Transformer model has revolutionized natural language processing and multimodal AI. 
    Unlike recurrent neural networks (RNNs) that process text sequentially, Transformers utilize 
    Multi-Head Self-Attention mechanisms to process all tokens in parallel.
    
    Key Innovations:
    1. Scaled Dot-Product Attention: Computes affinity between Query (Q), Key (K), and Value (V) matrices.
    2. Multi-Head Attention: Allows joint attention across representation subspaces.
    3. Positional Encoding: Injects sequence order information.
    4. Layer Normalization & Residual Connections: Ensures stable gradient propagation.
    """
    return sample_text, "Lecture 08: Transformer Architectures", "Computer Science / AI"


def run_studygraph():
    print("=" * 75)
    print("   STUDYGRAPH AI - MULTI-AGENT ACADEMIC WORKSPACE")
    print("=" * 75)
    
    content, title, subject = get_user_input()
    
    if not content.strip():
        print("❌ Error: Empty content provided. Exiting.")
        return
        
    app = build_studygraph_workflow()
    
    initial_state = {
        "raw_content": content,
        "metadata": DocumentMetadata(
            title=title,
            subject=subject,
            source_type="lecture_notes",
            word_count=0,
            pages_or_duration="N/A"
        ),
        "chunks": [],
        "key_concepts": [],
        "executive_summary": "",
        "quizzes": [],
        "flashcards": [],
        "concept_map_mermaid": "",
        "study_plan": [],
        "ppt_slides": [],
        "docx_sections": [],
        "quality_review": QualityReviewResult(),
        "logs": [],
        "status": "initialized"
    }
    
    config = {"configurable": {"thread_id": f"session_{int(time.time())}"}}
    
    print("\n[System] Starting Multi-Agent Workflow Execution...")
    t0 = time.time()
    final_state = app.invoke(initial_state, config=config)
    t1 = time.time()
    
    print("\n" + "=" * 75)
    print("   WORKFLOW COMPLETED SUCCESSFULLY!")
    print("=" * 75)
    print(f"Total Execution Time : {(t1 - t0):.2f} seconds")
    print(f"Status               : {final_state['status']}")
    print(f"Quizzes Generated    : {len(final_state['quizzes'])} questions")
    print(f"Flashcards Created   : {len(final_state['flashcards'])} cards")
    print(f"PPT Slides           : {len(final_state['ppt_slides'])} slides")
    print(f"Word Sections        : {len(final_state['docx_sections'])} sections")
    
    print("\n[Generated Artifact Output Files Saved to 'samples/output/']:")
    print("  1. study_pack.json")
    print("  2. STUDY_GUIDE.md")
    print("  3. presentation.pptx")
    print("  4. report.docx")
    print("=" * 75)


if __name__ == "__main__":
    run_studygraph()
