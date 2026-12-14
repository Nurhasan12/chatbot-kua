import logging
from langchain_core.language_models import BaseChatModel
from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def get_llm() -> BaseChatModel:
    """
    Initialize the LLM based on settings.

    Supported providers:
      - groq  : Free API via Groq Cloud (recommended)
      - gemini: Free tier via Google AI Studio
      - ollama: 100% local, no API key needed
    """
    settings = get_settings()
    provider = settings.llm_provider.lower()
    model = settings.llm_model

    logger.info(f"Initializing LLM provider={provider}, model={model}")

    if provider == "groq":
        from langchain_groq import ChatGroq
        if not settings.groq_api_key:
            raise ValueError(
                "GROQ_API_KEY is not set. "
                "Get a free key at https://console.groq.com/keys"
            )
        return ChatGroq(
            model=model,
            api_key=settings.groq_api_key,
            temperature=0.2,
            max_tokens=1536,
        )

    elif provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=model or "gemini-1.5-flash",
            temperature=0.2,
            max_output_tokens=1536,
        )

    elif provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=model or "llama3",
            temperature=0.2,
        )

    else:
        raise ValueError(
            f"Unsupported LLM provider: '{provider}'. "
            "Choose from: groq, gemini, ollama"
        )
