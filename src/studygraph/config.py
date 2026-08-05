"""
Configuration module for StudyGraph AI.
Supports 100% FREE LLM providers:
1. Google Gemini (Free API Key from Google AI Studio)
2. Ollama (100% Free Local Open-Source LLM running on your PC)
3. Groq (Free Cloud API Key from Groq Console)
4. OpenAI (Paid API Key)
5. Fallback Mock Mode (Zero setup required)
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def get_llm():
    """
    Auto-detects available LLM provider and returns a LangChain Chat Model.
    """
    google_key = os.getenv("GOOGLE_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    ollama_model = os.getenv("OLLAMA_MODEL", "").strip()
    
    # 1. Google Gemini (100% Free Tier API Key)
    if google_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            print("[LLM Config] Initialized FREE Google Gemini (gemini-2.5-flash).")
            return ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.2, google_api_key=google_key)
        except Exception as e:
            print(f"[LLM Config] Warning: Failed to initialize Google Gemini: {e}")
            
    # 2. Groq (100% Free Cloud API Key)
    if groq_key:
        try:
            from langchain_groq import ChatGroq
            print("[LLM Config] Initialized FREE Groq (llama-3.3-70b-versatile).")
            return ChatGroq(model="llama-3.3-70b-versatile", temperature=0.2, api_key=groq_key)
        except Exception as e:
            print(f"[LLM Config] Warning: Failed to initialize Groq: {e}")
            
    # 3. Ollama (100% Free Local GPU/CPU Model)
    if ollama_model:
        try:
            from langchain_community.chat_models import ChatOllama
            print(f"[LLM Config] Initialized FREE Local Ollama Model ({ollama_model}).")
            return ChatOllama(model=ollama_model, temperature=0.2)
        except Exception as e:
            print(f"[LLM Config] Warning: Failed to initialize Ollama: {e}")
            
    # 4. OpenAI (Paid Option)
    if openai_key and not openai_key.startswith("sk-proj-your"):
        try:
            from langchain_openai import ChatOpenAI
            print("[LLM Config] Initialized OpenAI (gpt-4o-mini).")
            return ChatOpenAI(model="gpt-4o-mini", temperature=0.2, api_key=openai_key)
        except Exception as e:
            print(f"[LLM Config] Warning: Failed to initialize OpenAI: {e}")
            
    # 5. Zero-Setup Fallback Mode
    print("[LLM Config] Notice: No active API keys set. Running agents in High-Fidelity Mock Mode.")
    return None
