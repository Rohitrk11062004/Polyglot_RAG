from src.core.settings import settings
from src.features.generation.groq_client import GroqClient
from src.features.generation.openrouter_client import OpenRouterClient


def get_generation_client(provider_override: str | None = None):
    provider = (provider_override or settings.llm_provider).lower()
    if provider == "openrouter":
        return OpenRouterClient()
    return GroqClient()

