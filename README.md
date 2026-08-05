# StudyGraph AI – Multi-Agent Academic Workspace & LangGraph Masterclass

An end-to-end multi-agent academic workspace built with **LangGraph**, designed to process PDFs, videos, and lecture notes into multi-format study materials (PowerPoint presentations, Word reports, concept maps, quizzes, flashcards, and personalized study plans).

---

## 📚 Learning Path & Project Structure

- `tutorials/`: Step-by-step hands-on LangGraph tutorials.
  - `01_langgraph_basics.py`: StateGraph, TypedDict State, Nodes, Edges, Invocation.
  - `02_conditional_routing.py`: Router logic and dynamic branching.
  - `03_memory_and_checkpoints.py`: State persistence, memory, and Human-in-the-Loop.
  - `04_parallel_execution.py`: Fan-out / Fan-in parallel nodes and subgraphs.
- `src/studygraph/`: Core production multi-agent system.
  - `agents/`: Document Ingestion, Retrieval, Content Generation, Reviewer, Exporter.
  - `graph.py`: Main compiled LangGraph workflow.
- `samples/`: Example academic documents and generated study packs.

---

## 🚀 Quick Start

1. Activate your virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. Run Lesson 1:
   ```powershell
   python tutorials/01_langgraph_basics.py
   ```
