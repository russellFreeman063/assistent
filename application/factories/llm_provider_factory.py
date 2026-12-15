
from typing import Any

from core.llm.base import LLMBase


class LLMProviderFactory:

    @staticmethod
    def create(engine_config: dict[str, Any]) -> LLMBase:
        """Создаёт LLM-провайдер согласно конфигурации."""

        if not isinstance(engine_config, dict):
            raise TypeError(
                "Конфигурация LLM должна быть словарём."
            )

        if engine_config.get("enabled") is not True:
            raise RuntimeError(
                "LLM отключена, генерация текстовых ответов невозможна."
            )

        provider_name = engine_config.get("provider")
        providers = engine_config.get("providers")

        if not isinstance(provider_name, str) or not provider_name:
            raise ValueError(
                "Не выбран LLM-провайдер."
            )

        if not isinstance(providers, dict):
            raise ValueError(
                "Некорректная конфигурация LLM-провайдеров."
            )

        provider_config = providers.get(provider_name)

        if not isinstance(provider_config, dict):
            raise ValueError(
                f"Нет настроек для LLM-провайдера: {provider_name}"
            )

        if provider_name == "ollama":
            from core.llm.providers.ollama import OllamaProvider

            return OllamaProvider(**provider_config)

        if provider_name == "llama_cpp":
                    from core.llm.providers.llama_cpp import LlamaCppProvider
        
                    return LlamaCppProvider(**provider_config)

        raise ValueError(
            f"Неизвестный LLM-провайдер: {provider_name}"
        )
