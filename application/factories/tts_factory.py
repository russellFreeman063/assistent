from typing import Any

from core.tts.base import TTSBase


class TTSFactory:

    @staticmethod
    def create(
        engine_config: dict[str, Any],
    ) -> TTSBase | None:
        """Создаёт TTS-провайдер согласно конфигурации."""

        if not isinstance(engine_config, dict):
            raise TypeError(
                "Конфигурация TTS должна быть словарём."
            )

        if engine_config.get("enabled") is False:
            return None

        if engine_config.get("enabled") is not True:
            raise ValueError(
                "Не задан параметр enabled для TTS."
            )

        provider_name = engine_config.get("provider")
        providers = engine_config.get("providers")

        if not isinstance(provider_name, str) or not provider_name:
            raise ValueError(
                "Не выбран TTS-провайдер."
            )

        if not isinstance(providers, dict):
            raise ValueError(
                "Некорректная конфигурация TTS-провайдеров."
            )

        provider_config = providers.get(provider_name)

        if not isinstance(provider_config, dict):
            raise ValueError(
                f"Нет настроек для TTS-провайдера: {provider_name}"
            )

        if provider_name == "silero":
            from core.tts.silero import SileroTTS

            return SileroTTS(**provider_config)

        raise ValueError(
            f"Неизвестный TTS-провайдер: {provider_name}"
        )
