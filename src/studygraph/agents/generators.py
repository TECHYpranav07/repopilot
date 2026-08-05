"""
StudyGraph AI - Premium Content Generation Agents (v2).
Uses Chain-of-Thought Reasoning, Expert Personas, and Rich Structured Outputs.
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from src.studygraph.state import StudyGraphState, QuizQuestion, Flashcard, StudyPlanItem
from src.studygraph.config import get_llm


# =============================================================================
# Enhanced Pydantic Schemas
# =============================================================================

class EnhancedQuizQuestion(BaseModel):
    id: int
    bloom_level: str = Field(description="Bloom's Taxonomy level: Remember, Understand, Apply, Analyze, Evaluate, or Create")
    question: str = Field(description="Clear, precise question that tests conceptual depth, not surface-level recall")
    options: List[str] = Field(description="Exactly 4 plausible options. Distractors must reflect real student misconceptions.")
    correct_answer: str = Field(description="The correct option string, verbatim from the options list")
    explanation: str = Field(description="Step-by-step reasoning: (1) why the correct answer is right, (2) why each distractor is wrong, referencing specific document content")
    citation_source: str = Field(description="Direct quote or section reference from the source document that supports the answer")


class LLMQuizResponse(BaseModel):
    reasoning: str = Field(description="Your step-by-step analysis of the key testable concepts before generating questions")
    quizzes: List[EnhancedQuizQuestion]


class EnhancedFlashcard(BaseModel):
    id: int
    topic: str = Field(description="Specific concept or mechanism name")
    front_prompt: str = Field(description="One atomic active-recall question (never Yes/No; always require explanation)")
    back_answer: str = Field(description="Precise answer: 1-2 sentences defining the concept, followed by a concrete example or formula if applicable")
    mnemonic_hint: str = Field(default="", description="Optional memory aid, acronym, or analogy to help retention")
    difficulty: str = Field(description="Easy, Medium, or Hard based on cognitive load")


class LLMFlashcardResponse(BaseModel):
    reasoning: str = Field(description="Your analysis of which concepts are most exam-worthy and why")
    flashcards: List[EnhancedFlashcard]


class LLMConceptMapResponse(BaseModel):
    reasoning: str = Field(description="Your analysis of the document's conceptual hierarchy and relationships before building the diagram")
    mermaid_diagram: str = Field(description="Complete valid Mermaid graph TD diagram. Use subgraph blocks to group related concepts. Use labeled edges with -- 'relationship' --> syntax. Quote all node labels containing special characters.")


class EnhancedStudyPlanItem(BaseModel):
    day: int
    focus_topic: str = Field(description="Specific topic or concept cluster for this day")
    learning_objective: str = Field(default="", description="What the student should be able to do after completing this day")
    task_type: str = Field(description="Specific learning activity: e.g. 'Annotated Reading', 'Practice Problems', 'Teach-Back Exercise'")
    recommended_duration_mins: int
    resources: str = Field(default="", description="Suggested resources: textbook sections, video timestamps, or flashcard sets")


class LLMStudyPlanResponse(BaseModel):
    reasoning: str = Field(description="Your pedagogical rationale for the learning sequence")
    plan_items: List[EnhancedStudyPlanItem]


class LLMPptSlide(BaseModel):
    slide_number: int
    title: str = Field(description="Action-oriented headline (e.g. 'How Self-Attention Enables Parallel Processing')")
    subtitle: str = Field(default="", description="Category tag or section label")
    bullet_points: List[str] = Field(default_factory=list, description="3-5 concise, insight-driven bullet points. Lead with the takeaway, not background.")
    speaker_notes: str = Field(default="", description="Expanded talking points for the presenter (2-3 sentences)")
    layout_type: str = Field(default="content", description="title, content, comparison, or summary")


class LLMPptResponse(BaseModel):
    reasoning: str = Field(description="Your analysis of the optimal narrative arc for presenting this material")
    slides: List[LLMPptSlide]


class LLMDocxSection(BaseModel):
    section_id: int
    heading: str = Field(description="Numbered academic heading")
    body: str = Field(description="Substantive analysis paragraph (minimum 3-4 sentences). Explain mechanisms, cite evidence, and connect to broader context.")
    key_takeaway: str = Field(default="", description="One-sentence summary of the section's most important insight")
    further_reading: str = Field(default="", description="Suggested follow-up topics or references")


class LLMDocxResponse(BaseModel):
    reasoning: str = Field(description="Your analysis of how to structure the report for maximum clarity")
    sections: List[LLMDocxSection]


# =============================================================================
# Premium Generator Agents with Chain-of-Thought Reasoning
# =============================================================================

def quiz_generator_node(state: StudyGraphState) -> Dict[str, Any]:
    """Quiz Agent: Chain-of-thought examiner with Bloom's Taxonomy tagging."""
    print("  [Parallel Worker] Quiz Generator (v2 - Reasoning Mode)...")
    llm = get_llm()
    content = state.get("raw_content", "")
    title = state.get("metadata").title if state.get("metadata") else "Document"
    concepts = state.get("key_concepts", [])

    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(LLMQuizResponse)
            prompt = (
                "You are a Senior University Examiner with 20 years of assessment design experience.\n\n"
                "TASK: Generate 4 rigorous multiple-choice questions from the document below.\n\n"
                "THINK STEP BY STEP:\n"
                "1. First, identify the 4 most important testable concepts in the document.\n"
                "2. For each concept, determine the appropriate Bloom's Taxonomy level (aim for Apply, Analyze, or Evaluate).\n"
                "3. Craft the question stem to require reasoning, not just pattern matching.\n"
                "4. Design 3 distractors that reflect real misconceptions students commonly hold.\n"
                "5. Write explanations that teach - explain why each wrong answer fails.\n"
                "6. Cite the specific passage or section that supports the correct answer.\n\n"
                f"KEY CONCEPTS EXTRACTED: {', '.join(concepts)}\n\n"
                f"--- SOURCE DOCUMENT: '{title}' ---\n{content}\n--- END ---"
            )
            res: LLMQuizResponse = structured_llm.invoke(prompt)
            print("  -> [Quiz Agent] Reasoning-based quizzes generated!")
            return {
                "quizzes": [q.model_dump() for q in res.quizzes],
                "logs": [f"[Quiz Agent] Generated {len(res.quizzes)} reasoning-based exam MCQs."]
            }
        except Exception as e:
            print(f"  -> [Quiz Agent] LLM notice ({e}). Using fallback.")

    concepts = concepts or ["General Subject"]
    quizzes = [
        QuizQuestion(id=idx, question=f"Which statement best describes '{c}'?",
            options=[f"{c} is foundational.", f"{c} is obsolete.", f"{c} is cosmetic.", f"{c} is unrelated."],
            correct_answer=f"{c} is foundational.", explanation=f"{c} plays a key role.", citation_source=f"Section {idx}"
        ).model_dump() for idx, c in enumerate(concepts[:4], 1)
    ]
    return {"quizzes": quizzes, "logs": [f"[Quiz Agent] {len(quizzes)} fallback quizzes."]}


def flashcard_generator_node(state: StudyGraphState) -> Dict[str, Any]:
    """Flashcard Agent: Cognitive science-backed active recall cards with mnemonics."""
    print("  [Parallel Worker] Flashcard Generator (v2 - Reasoning Mode)...")
    llm = get_llm()
    content = state.get("raw_content", "")
    concepts = state.get("key_concepts", [])

    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(LLMFlashcardResponse)
            prompt = (
                "You are a Cognitive Science Expert specializing in evidence-based learning techniques.\n\n"
                "TASK: Generate 5 high-yield active-recall flashcards.\n\n"
                "THINK STEP BY STEP:\n"
                "1. Identify the 5 most exam-critical concepts (prioritize mechanisms, formulas, and distinctions).\n"
                "2. For each card, write one atomic question that forces retrieval (no yes/no questions).\n"
                "3. Write answers that are precise and memorable (definition + function + example).\n"
                "4. Add a mnemonic hint or analogy where helpful.\n"
                "5. Assign difficulty based on cognitive load: Easy (recall), Medium (understand), Hard (apply/analyze).\n\n"
                f"KEY CONCEPTS: {', '.join(concepts)}\n\n"
                f"--- SOURCE DOCUMENT ---\n{content}\n--- END ---"
            )
            res: LLMFlashcardResponse = structured_llm.invoke(prompt)
            print("  -> [Flashcard Agent] Reasoning-based flashcards generated!")
            return {
                "flashcards": [c.model_dump() for c in res.flashcards],
                "logs": [f"[Flashcard Agent] Created {len(res.flashcards)} evidence-based flashcards."]
            }
        except Exception as e:
            print(f"  -> [Flashcard Agent] LLM notice ({e}). Using fallback.")

    cards = [
        Flashcard(id=idx, topic=c, front_prompt=f"Explain {c}.", back_answer=f"{c} is a key concept.", difficulty="Medium"
        ).model_dump() for idx, c in enumerate((concepts or ["Overview"])[:5], 1)
    ]
    return {"flashcards": cards, "logs": [f"[Flashcard Agent] {len(cards)} fallback flashcards."]}


def concept_map_generator_node(state: StudyGraphState) -> Dict[str, Any]:
    """Concept Map Agent: Builds rich hierarchical Mermaid diagrams with subgraphs and labeled edges."""
    print("  [Parallel Worker] Concept Map Generator (v2 - Reasoning Mode)...")
    llm = get_llm()
    content = state.get("raw_content", "")
    title = state.get("metadata").title if state.get("metadata") else "Document"
    concepts = state.get("key_concepts", [])

    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(LLMConceptMapResponse)
            prompt = (
                "You are a Knowledge Architect and Information Designer.\n\n"
                "TASK: Create a comprehensive Mermaid concept map from the document.\n\n"
                "THINK STEP BY STEP:\n"
                "1. Identify the central thesis or main concept of the document.\n"
                "2. Identify 3-4 major sub-topics or components.\n"
                "3. For each sub-topic, identify 2-3 specific details, examples, or mechanisms.\n"
                "4. Map the RELATIONSHIPS between concepts using descriptive edge labels.\n"
                "5. Group related concepts into subgraph blocks.\n\n"
                "OUTPUT FORMAT RULES:\n"
                "- Use 'graph TD' (top-down) layout.\n"
                "- Use subgraph blocks: subgraph \"Group Name\" ... end\n"
                "- Use labeled edges: A -- \"relationship\" --> B\n"
                "- Quote ALL node labels that contain special characters: A[\"Label (with parens)\"]\n"
                "- Use short, clear node IDs (A, B, C1, C2, etc.).\n"
                "- Include at least 10-15 nodes and 12-18 edges.\n"
                "- Do NOT use ```mermaid fences. Return only the raw diagram code.\n\n"
                f"TITLE: '{title}'\n"
                f"KEY CONCEPTS: {', '.join(concepts)}\n\n"
                f"--- SOURCE DOCUMENT ---\n{content}\n--- END ---"
            )
            res: LLMConceptMapResponse = structured_llm.invoke(prompt)
            diagram = res.mermaid_diagram.strip()
            # Strip markdown fences if the LLM wrapped them
            if diagram.startswith("```"):
                lines = diagram.split("\n")
                lines = [l for l in lines if not l.strip().startswith("```")]
                diagram = "\n".join(lines).strip()
            print("  -> [Concept Map Agent] Rich hierarchical concept map generated!")
            return {
                "concept_map_mermaid": diagram,
                "logs": ["[Concept Map Agent] Built rich hierarchical Mermaid concept map with subgraphs."]
            }
        except Exception as e:
            print(f"  -> [Concept Map Agent] LLM notice ({e}). Using fallback.")

    concepts = concepts or ["Main Concept"]
    lines = ["graph TD", f'    ROOT["{title}"]']
    for idx, c in enumerate(concepts[:5], 1):
        lines.append(f'    ROOT --> C{idx}["{c}"]')
    return {"concept_map_mermaid": "\n".join(lines), "logs": ["[Concept Map Agent] Fallback concept map."]}


def study_plan_generator_node(state: StudyGraphState) -> Dict[str, Any]:
    """Study Plan Agent: Progressive mastery schedule with learning objectives."""
    print("  [Parallel Worker] Study Plan Generator (v2 - Reasoning Mode)...")
    llm = get_llm()
    content = state.get("raw_content", "")
    concepts = state.get("key_concepts", [])

    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(LLMStudyPlanResponse)
            prompt = (
                "You are an Academic Performance Coach with expertise in spaced repetition and progressive mastery.\n\n"
                "TASK: Build a 5-day learning schedule.\n\n"
                "THINK STEP BY STEP:\n"
                "1. Day 1: Foundation - survey and vocabulary building.\n"
                "2. Day 2: Deep dive - understand mechanisms and relationships.\n"
                "3. Day 3: Application - solve problems and work through examples.\n"
                "4. Day 4: Synthesis - connect concepts, compare/contrast, build mental models.\n"
                "5. Day 5: Assessment - self-test with flashcards and practice quizzes, identify gaps.\n\n"
                "For each day provide: specific focus topic, clear learning objective, activity type, duration (30-90 mins), and suggested resources.\n\n"
                f"KEY CONCEPTS: {', '.join(concepts)}\n\n"
                f"--- SOURCE DOCUMENT ---\n{content}\n--- END ---"
            )
            res: LLMStudyPlanResponse = structured_llm.invoke(prompt)
            print("  -> [Study Plan Agent] Progressive mastery plan generated!")
            return {
                "study_plan": [item.model_dump() for item in res.plan_items],
                "logs": [f"[Study Plan Agent] Created {len(res.plan_items)}-day progressive mastery plan."]
            }
        except Exception as e:
            print(f"  -> [Study Plan Agent] LLM notice ({e}). Using fallback.")

    plan = [
        StudyPlanItem(day=d, focus_topic=f"Topic {d}", task_type="Review", recommended_duration_mins=30+d*10).model_dump()
        for d in range(1, 6)
    ]
    return {"study_plan": plan, "logs": [f"[Study Plan Agent] {len(plan)}-day fallback plan."]}


def presentation_outline_node(state: StudyGraphState) -> Dict[str, Any]:
    """PPT Agent: Narrative-arc presentation with speaker notes."""
    print("  [Parallel Worker] PPT Outline (v2 - Reasoning Mode)...")
    llm = get_llm()
    content = state.get("raw_content", "")
    title = state.get("metadata").title if state.get("metadata") else "Presentation"
    concepts = state.get("key_concepts", [])

    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(LLMPptResponse)
            prompt = (
                "You are a Principal Presentation Designer at McKinsey & Company.\n\n"
                "TASK: Structure a 6-slide executive presentation.\n\n"
                "THINK STEP BY STEP:\n"
                "1. Slide 1 (Title): Compelling title + subtitle with scope. layout_type='title'.\n"
                "2. Slide 2 (Executive Summary): 3 key takeaways that frame the entire talk. layout_type='content'.\n"
                "3. Slide 3 (Core Mechanism): The central concept explained with 4 clear bullet points. layout_type='content'.\n"
                "4. Slide 4 (Technical Deep-Dive): Specific details, formulas, or architecture. layout_type='content'.\n"
                "5. Slide 5 (Applications & Impact): Real-world uses and significance. layout_type='content'.\n"
                "6. Slide 6 (Summary & Next Steps): Key conclusions and recommended actions. layout_type='summary'.\n\n"
                "RULES:\n"
                "- Each bullet point must lead with the insight, not background context.\n"
                "- Include speaker_notes with 2-3 sentences of expanded talking points per slide.\n"
                "- Use action-oriented titles (e.g. 'Self-Attention Enables Parallel Token Processing').\n\n"
                f"TITLE: '{title}'\n"
                f"KEY CONCEPTS: {', '.join(concepts)}\n\n"
                f"--- SOURCE DOCUMENT ---\n{content}\n--- END ---"
            )
            res: LLMPptResponse = structured_llm.invoke(prompt)
            print("  -> [PPT Agent] Narrative-arc presentation generated!")
            return {
                "ppt_slides": [s.model_dump() for s in res.slides],
                "logs": [f"[PPT Agent] Structured {len(res.slides)}-slide executive deck with speaker notes."]
            }
        except Exception as e:
            print(f"  -> [PPT Agent] LLM notice ({e}). Using fallback.")

    meta = state.get("metadata")
    slides = [
        {"slide_number": 1, "title": meta.title if meta else "Presentation", "subtitle": "Overview", "layout_type": "title"},
        {"slide_number": 2, "title": "Key Concepts", "bullet_points": concepts[:4], "layout_type": "content"},
        {"slide_number": 3, "title": "Conclusion", "bullet_points": ["Review study pack"], "layout_type": "summary"}
    ]
    return {"ppt_slides": slides, "logs": [f"[PPT Agent] {len(slides)} fallback slides."]}


def report_outline_node(state: StudyGraphState) -> Dict[str, Any]:
    """Report Agent: In-depth academic report with key takeaways and further reading."""
    print("  [Parallel Worker] DOCX Report (v2 - Reasoning Mode)...")
    llm = get_llm()
    content = state.get("raw_content", "")
    title = state.get("metadata").title if state.get("metadata") else "Report"
    concepts = state.get("key_concepts", [])

    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(LLMDocxResponse)
            prompt = (
                "You are a Senior Academic Technical Writer publishing in a peer-reviewed journal.\n\n"
                "TASK: Write a 4-section structured academic report.\n\n"
                "THINK STEP BY STEP:\n"
                "1. Section 1 - Introduction & Background: Establish context, define the problem space, and state the document's thesis. (3-4 sentences minimum)\n"
                "2. Section 2 - Core Mechanisms & Theory: Explain the key technical concepts, innovations, and how they work together. Use precise language. (4-5 sentences minimum)\n"
                "3. Section 3 - Applications & Significance: Discuss real-world impact, practical applications, and why this matters. (3-4 sentences minimum)\n"
                "4. Section 4 - Critical Analysis & Future Directions: Evaluate strengths, limitations, open questions, and where the field is heading. (3-4 sentences minimum)\n\n"
                "For each section: provide a key_takeaway (one-sentence insight) and further_reading suggestion.\n\n"
                f"TITLE: '{title}'\n"
                f"KEY CONCEPTS: {', '.join(concepts)}\n\n"
                f"--- SOURCE DOCUMENT ---\n{content}\n--- END ---"
            )
            res: LLMDocxResponse = structured_llm.invoke(prompt)
            print("  -> [Report Agent] In-depth academic report generated!")
            return {
                "docx_sections": [s.model_dump() for s in res.sections],
                "logs": [f"[Report Agent] Structured {len(res.sections)}-section academic report."]
            }
        except Exception as e:
            print(f"  -> [Report Agent] LLM notice ({e}). Using fallback.")

    sections = [
        {"section_id": 1, "heading": "1. Introduction", "body": state.get("executive_summary", ""), "key_takeaway": "Overview.", "further_reading": ""},
        {"section_id": 2, "heading": "2. Analysis", "body": f"Concepts: {', '.join(concepts)}", "key_takeaway": "Core analysis.", "further_reading": ""},
        {"section_id": 3, "heading": "3. Conclusion", "body": "Processing complete.", "key_takeaway": "Summary.", "further_reading": ""}
    ]
    return {"docx_sections": sections, "logs": [f"[Report Agent] {len(sections)} fallback sections."]}
