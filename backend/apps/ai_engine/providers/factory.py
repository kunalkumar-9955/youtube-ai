import os
from django.conf import settings
from .base import BaseAIProvider
from .ollama_provider import OllamaProvider
from .fallback_provider import FallbackAIProvider

def get_ai_provider(model_name: str = None) -> BaseAIProvider:
    """
    Factory creating configured AI provider.
    Checks Ollama availability; uses FallbackAIProvider if Ollama daemon is offline.
    """
    ollama_url = getattr(settings, 'OLLAMA_BASE_URL', os.getenv('OLLAMA_BASE_URL', 'http://127.0.0.1:11434'))
    target_model = model_name or getattr(settings, 'DEFAULT_LLM_MODEL', os.getenv('DEFAULT_LLM_MODEL', 'qwen2.5:3b'))

    ollama = OllamaProvider(base_url=ollama_url, model_name=target_model)
    health = ollama.health_check()
    if health.get('status') == 'connected':
        return ollama

    # Graceful fallback to guaranteed local simulated engine
    return FallbackAIProvider(model_name=f"local-fallback-{target_model}")

