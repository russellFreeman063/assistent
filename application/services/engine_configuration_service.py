from typing import Any
from copy import deepcopy

from domain.models.engine_config import DEFAULT_ENGINE_CONFIG


SUPPORTED_LLM_PROVIDERS = {
    "ollama",
    "llama_cpp",
}


class EngineConfigurationService:

    def __init__(self, config_store):
        self.config_store = config_store

    def get_llm_configuration(self) -> dict[str, Any]:
        """Возвращает конфигурацию LLM."""
        return self.config_store.get_engine("llm")

    def update_llm_configuration(
        self,
        provider: str,
        provider_settings: dict[str, Any],
        enabled: bool | None = None,
    ) -> dict[str, Any]:
        """Сохраняет настройки выбранного LLM-провайдера."""

        if provider not in SUPPORTED_LLM_PROVIDERS:
            raise ValueError(
                f"Неподдерживаемый LLM-провайдер: {provider}"
            )

        if not isinstance(provider_settings, dict):
            raise TypeError(
                "Настройки провайдера должны быть словарём."
            )

        if enabled is not None and type(enabled) is not bool:
            raise TypeError(
                "Параметр enabled должен иметь тип bool."
            )

        current_config = self.get_llm_configuration()

        current_settings = (
            current_config["providers"].get(provider, {})
        )

        merged_settings = {
            **current_settings,
            **provider_settings,
        }

        llm_update = {
            "provider": provider,
            "providers": {
                provider: merged_settings,
            },
        }

        if enabled is not None:
            llm_update["enabled"] = enabled

        self.config_store.update({
            "llm": llm_update,
        })

        return self.get_llm_configuration()

    def get_default_llm_configurations(self) -> dict[str, Any]:
        """Возвращает значения по умолчанию для всех LLM-провайдеров."""
        return deepcopy(
            DEFAULT_ENGINE_CONFIG["llm"]["providers"]
        )