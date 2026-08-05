"""
Document Ingestion & Understanding Agent for StudyGraph AI.
"""

from typing import List, Dict, Any
from src.studygraph.state import StudyGraphState, DocumentMetadata


def ingest_document_node(state: StudyGraphState) -> Dict[str, Any]:
    """
    Ingests raw academic material (PDF text, video transcript, lecture notes),
    performs text chunking, and extracts core concept tokens.
    """
    raw_text = state.get("raw_content", "").strip()
    metadata: DocumentMetadata = state.get("metadata", DocumentMetadata())
    
    if not raw_text:
        return {
            "status": "error_empty_input",
            "logs": ["[Ingestion Agent] Error: Empty document content provided."]
        }
    
    # 1. Calculate word count
    words = raw_text.split()
    metadata.word_count = len(words)
    
    # 2. Simple chunking strategy (by paragraphs / blocks of ~150 words)
    chunk_size = 150
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    
    # 3. Key concept extraction (candidate terms)
    stopwords = {"the", "a", "an", "in", "on", "of", "and", "or", "is", "are", "to", "for", "with", "this", "that", "it"}
    tokens = [w.strip(".,;:()[]{}").lower() for w in words if len(w) > 4 and w.lower() not in stopwords]
    
    # Simple frequency counting for concept extraction
    freq: Dict[str, int] = {}
    for token in tokens:
        freq[token] = freq.get(token, 0) + 1
        
    top_concepts = [term.capitalize() for term, count in sorted(freq.items(), key=lambda x: x[1], reverse=True)[:6]]
    
    # 4. Generate Executive Summary
    summary = f"Academic summary for subject [{metadata.subject}]: '{raw_text[:200]}...'"
    
    log_msg = f"[Ingestion Agent] Ingested '{metadata.title}' ({metadata.word_count} words into {len(chunks)} chunks). Concepts: {top_concepts}"
    print(log_msg)
    
    return {
        "metadata": metadata,
        "chunks": chunks,
        "key_concepts": top_concepts,
        "executive_summary": summary,
        "logs": [log_msg],
        "status": "document_ingested"
    }
