from typing import Any
from copy import deepcopy

from domain.models.engine_config import DEFAULT_ENGINE_CONFIG


SUPPORTED_LLM_PROVIDERS = {
    "ollama",
    "llama_cpp",
}

SUPPORTED_ASR_PROVIDERS = {
    "faster_whisper",
}

SUPPORTED_ASR_DEVICES = {
    "cpu",
    "cuda",
    "auto",
}

SUPPORTED_ASR_COMPUTE_TYPES = {
    "default",
    "auto",
    "float32",
    "float16",
    "bfloat16",
    "int16",
    "int8",
    "int8_float32",
    "int8_float16",
    "int8_bfloat16",
}

ASR_SETTINGS_KEYS = {
    "model_size",
    "device",
    "compute_type",
    "local_files_only",
    "language",
    "beam_size",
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

     # --------------------------------------------------
    # Конфигурация ASR
    # --------------------------------------------------

    def get_asr_configuration(self) -> dict[str, Any]:
        """Возвращает конфигурацию распознавания речи."""

        return self.config_store.get_engine("asr")

    def update_asr_configuration(
        self,
        provider: str,
        provider_settings: dict[str, Any],
        enabled: bool | None = None,
    ) -> dict[str, Any]:
        """Сохраняет настройки выбранного ASR-провайдера."""

        if provider not in SUPPORTED_ASR_PROVIDERS:
            raise ValueError(
                f"Неподдерживаемый ASR-провайдер: {provider}"
            )

        if not isinstance(provider_settings, dict):
            raise TypeError(
                "Настройки ASR-провайдера должны быть словарём."
            )

        if enabled is not None and type(enabled) is not bool:
            raise TypeError(
                "Параметр enabled должен иметь тип bool."
            )

        unknown_keys = set(provider_settings) - ASR_SETTINGS_KEYS

        if unknown_keys:
            raise ValueError(
                "Неизвестные параметры ASR: "
                + ", ".join(sorted(unknown_keys))
            )

        current_config = self.get_asr_configuration()

        current_settings = (
            current_config["providers"].get(provider, {})
        )

        merged_settings = {
            **current_settings,
            **provider_settings,
        }

        self._validate_asr_settings(merged_settings)

        asr_update = {
            "provider": provider,
            "providers": {
                provider: merged_settings,
            },
        }

        if enabled is not None:
            asr_update["enabled"] = enabled

        self.config_store.update({
            "asr": asr_update,
        })

        return self.get_asr_configuration()

    def get_default_asr_configurations(self) -> dict[str, Any]:
        """Возвращает настройки ASR по умолчанию."""

        return deepcopy(
            DEFAULT_ENGINE_CONFIG["asr"]["providers"]
        )

    @staticmethod
    def _validate_asr_settings(settings: dict[str, Any]):
        """Проверяет параметры Faster Whisper."""

        model_size = settings.get("model_size")

        if not isinstance(model_size, str) or not model_size.strip():
            raise ValueError(
                "Не указана модель Whisper."
            )

        device = settings.get("device")

        if device not in SUPPORTED_ASR_DEVICES:
            raise ValueError(
                f"Неподдерживаемое устройство ASR: {device}"
            )

        compute_type = settings.get("compute_type")

        if compute_type not in SUPPORTED_ASR_COMPUTE_TYPES:
            raise ValueError(
                f"Неподдерживаемый compute_type: {compute_type}"
            )

        language = settings.get("language")

        if language == "auto":
            language = None
            settings["language"] = None

        if (
            language is not None
            and (
                not isinstance(language, str)
                or not language.strip()
            )
        ):
            raise ValueError(
                "Язык должен быть кодом языка или None."
            )

        beam_size = settings.get("beam_size")

        if (
            type(beam_size) is not int
            or not 1 <= beam_size <= 20
        ):
            raise ValueError(
                "beam_size должен быть целым числом от 1 до 20."
            )

        local_files_only = settings.get("local_files_only")

        if type(local_files_only) is not bool:
            raise ValueError(
                "local_files_only должен иметь тип bool."
            )