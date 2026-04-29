from typing import Any
from providers.base import ProviderRegistry
from providers.openai_provider import OpenAIProvider
from providers.anthropic_provider import AnthropicProvider
from providers.gemini_provider import GeminiProvider
from providers.ollama_provider import OllamaProvider
from providers.deepseek_provider import DeepSeekProvider
from providers.ollama_cloud_provider import OllamaCloudProvider

def build_registry(settings: Any) -> ProviderRegistry:
    registry = ProviderRegistry()
    registry.register(OpenAIProvider(settings.openai_api_key))
    registry.register(AnthropicProvider(settings.anthropic_api_key))
    registry.register(GeminiProvider(settings.gemini_api_key))
    registry.register(OllamaProvider(settings.ollama_base_url))
    registry.register(DeepSeekProvider(settings.deepseek_api_key, settings.deepseek_base_url))
    registry.register(OllamaCloudProvider(settings.ollama_cloud_api_key, settings.ollama_cloud_base_url))
    return registry
