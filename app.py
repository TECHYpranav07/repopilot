"""
Streamlit Web UI Application for StudyGraph AI - Multi-Agent Academic Workspace.
Run with: streamlit run app.py
"""

import sys
import os
import json
import streamlit as st

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from src.studygraph.graph import build_studygraph_workflow
from src.studygraph.state import DocumentMetadata, QualityReviewResult

st.set_page_config(
    page_title="StudyGraph AI - Multi-Agent Academic Workspace",
    page_icon="🎓",
    layout="wide"
)

st.title("🎓 StudyGraph AI")
st.subheader("Autonomous Multi-Agent Workspace: Turn Notes & Materials into PPTX, DOCX, Quizzes, Flashcards & Mindmaps")

# Sidebar Configuration
st.sidebar.header("⚙️ Configuration")
model_provider = st.sidebar.selectbox("LLM Provider", ["Google Gemini (gemini-2.5-flash)", "Groq", "Ollama (Local)", "Mock Mode"])
output_dir = "samples/output"

# Main Input Section
col1, col2 = st.columns([2, 1])

with col1:
    document_title = st.text_input("Document / Lecture Title", value="Intro to Machine Learning")
    subject = st.text_input("Academic Subject", value="Computer Science")
    raw_text = st.text_area(
        "Paste your lecture notes, video transcript, or document text below:",
        height=250,
        placeholder="Paste lecture text here..."
    )

with col2:
    st.info("💡 **What StudyGraph AI Generates:**\n- ❓ Multiple-Choice Quiz Deck\n- 🎴 Active Recall Flashcards\n- 🧠 Mermaid Mindmap & Concept Map\n- 📅 5-Day Personal Study Plan\n- 📊 PowerPoint Deck (.pptx)\n- 📝 Word Report (.docx)")
    uploaded_file = st.file_uploader("Or upload a .txt / .md file:", type=["txt", "md"])
    if uploaded_file is not None:
        raw_text = uploaded_file.read().decode("utf-8", errors="ignore")
        st.success(f"Loaded {len(raw_text.split())} words from uploaded file.")

if st.button("🚀 Generate Multi-Agent Study Pack", type="primary", use_container_width=True):
    if not raw_text.strip():
        st.error("Please provide lecture text or upload a document file.")
    else:
        with st.spinner("🤖 Multi-Agent Graph executing (Ingestion -> 6 Parallel Generators -> Quality Reviewer -> Exporters)..."):
            app = build_studygraph_workflow()
            initial_state = {
                "raw_content": raw_text,
                "metadata": DocumentMetadata(
                    title=document_title,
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
            
            config = {"configurable": {"thread_id": "streamlit_session"}}
            final_state = app.invoke(initial_state, config=config)
            
            st.success("🎉 Multi-Agent Generation Completed Successfully!")
            
            # Tabs for viewing generated artifacts
            tab1, tab2, tab3, tab4, tab5 = st.tabs(["❓ Quiz Bank", "🎴 Flashcards", "🧠 Concept Map", "📅 Study Plan", "📥 Export Downloads"])
            
            with tab1:
                st.header("❓ Self-Assessment Quiz Bank")
                for q in final_state.get("quizzes", []):
                    st.markdown(f"### Q{q.get('id')}: {q.get('question')}")
                    st.radio("Select Answer:", q.get("options", []), key=f"q_{q.get('id')}")
                    with st.expander("Show Correct Answer & Citation"):
                        st.write(f"**Correct Answer:** {q.get('correct_answer')}")
                        st.write(f"**Explanation:** {q.get('explanation')}")
                        st.write(f"**Source Citation:** {q.get('citation_source')}")

            with tab2:
                st.header("🎴 Active Recall Flashcard Deck")
                for card in final_state.get("flashcards", []):
                    with st.expander(f"🎴 {card.get('topic')} ({card.get('difficulty')})"):
                        st.markdown(f"**Front Question:** {card.get('front_prompt')}")
                        st.markdown(f"**Back Answer:** {card.get('back_answer')}")

            with tab3:
                st.header("🧠 Mermaid Mindmap & Concept Map")
                st.code(final_state.get("concept_map_mermaid", ""), language="mermaid")

            with tab4:
                st.header("📅 Personalized 5-Day Study Schedule")
                for item in final_state.get("study_plan", []):
                    st.markdown(f"**Day {item.get('day')}** ({item.get('recommended_duration_mins')} mins): *{item.get('focus_topic')}* - {item.get('task_type')}")

            with tab5:
                st.header("📥 Download Generated Documents")
                c1, c2, c3 = st.columns(3)
                
                pptx_path = os.path.join(output_dir, "presentation.pptx")
                docx_path = os.path.join(output_dir, "report.docx")
                md_path = os.path.join(output_dir, "STUDY_GUIDE.md")
                
                if os.path.exists(pptx_path):
                    with open(pptx_path, "rb") as f:
                        c1.download_button("📊 Download PowerPoint (.pptx)", f, file_name="presentation.pptx", mime="application/vnd.openxmlformats-officedocument.presentationml.presentation")
                        
                if os.path.exists(docx_path):
                    with open(docx_path, "rb") as f:
                        c2.download_button("📝 Download Word Report (.docx)", f, file_name="report.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                        
                if os.path.exists(md_path):
                    with open(md_path, "rb") as f:
                        c3.download_button("📄 Download Markdown Guide (.md)", f, file_name="STUDY_GUIDE.md", mime="text/markdown")
