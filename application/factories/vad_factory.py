from typing import Any

from core.speech.vad import VADBase


class VADFactory:

    @staticmethod
    def create(
        engine_config: dict[str, Any],
    ) -> VADBase | None:
        """Создаёт VAD-провайдер согласно конфигурации."""

        if not isinstance(engine_config, dict):
            raise TypeError(
                "Конфигурация VAD должна быть словарём."
            )

        if engine_config.get("enabled") is False:
            return None

        if engine_config.get("enabled") is not True:
            raise ValueError(
                "Не задан параметр enabled для VAD."
            )

        provider_name = engine_config.get("provider")
        providers = engine_config.get("providers")

        if not isinstance(provider_name, str) or not provider_name:
            raise ValueError(
                "Не выбран VAD-провайдер."
            )

        if not isinstance(providers, dict):
            raise ValueError(
                "Некорректная конфигурация VAD-провайдеров."
            )

        provider_config = providers.get(provider_name)

        if not isinstance(provider_config, dict):
            raise ValueError(
                f"Нет настроек для VAD-провайдера: {provider_name}"
            )

        if provider_name == "silero":
            from core.speech.vad.silero import SileroVAD

            return SileroVAD(**provider_config)

        raise ValueError(
            f"Неизвестный VAD-провайдер: {provider_name}"
        )
