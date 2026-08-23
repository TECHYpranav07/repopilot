"""
Pluggable LLM provider factory.
Provides a flexible abstraction to swap between OpenAI, Anthropic, Google, or local models.
"""

from typing import Any
from repopilot.config import settings


def get_llm(
    provider: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
) -> Any:
    """
    Factory function returning a LangChain-compatible ChatModel instance.

    Args:
        provider: LLM provider name (openai, anthropic, google, ollama). Defaults to config.
        model: Model identifier. Defaults to config.
        temperature: Generation temperature. Defaults to config.

    Returns:
        BaseChatModel: Configured chat model instance.
    """
    active_provider = provider or settings.llm_provider
    active_model = model or settings.llm_model
    active_temp = temperature if temperature is not None else settings.llm_temperature

    if active_provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=active_model,
            temperature=active_temp,
            api_key=settings.openai_api_key,
        )
    elif active_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=active_model,
            temperature=active_temp,
            api_key=settings.anthropic_api_key,
        )
    elif active_provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=active_model,
            temperature=active_temp,
            google_api_key=settings.google_api_key,
        )
    else:
        raise ValueError(f"Unsupported LLM provider: {active_provider}")
