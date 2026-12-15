from typing import Any

from core.speech.recognizer.base import RecognizerBase


class ASRFactory:

    @staticmethod
    def create(
        engine_config: dict[str, Any],
    ) -> RecognizerBase | None:
        """Создаёт ASR-провайдер согласно конфигурации."""

        if not isinstance(engine_config, dict):
            raise TypeError(
                "Конфигурация ASR должна быть словарём."
            )

        if engine_config.get("enabled") is False:
            return None

        if engine_config.get("enabled") is not True:
            raise ValueError(
                "Не задан параметр enabled для ASR."
            )

        provider_name = engine_config.get("provider")
        providers = engine_config.get("providers")

        if not isinstance(provider_name, str) or not provider_name:
            raise ValueError(
                "Не выбран ASR-провайдер."
            )

        if not isinstance(providers, dict):
            raise ValueError(
                "Некорректная конфигурация ASR-провайдеров."
            )

        provider_config = providers.get(provider_name)

        if not isinstance(provider_config, dict):
            raise ValueError(
                f"Нет настроек для ASR-провайдера: {provider_name}"
            )

        if provider_name == "faster_whisper":
            try:
                from core.speech.recognizer.faster_whisper import (
                    FasterWhisperRecognizer,
                )

            except ModuleNotFoundError as exc:
                missing_module = exc.name or "неизвестный модуль"

                raise RuntimeError(
                    "Не удалось загрузить Faster Whisper: "
                    f"не найден модуль «{missing_module}». "
                    "Проверьте установку faster-whisper и его зависимостей."
                ) from exc

            except (ImportError, OSError) as exc:
                raise RuntimeError(
                    "Не удалось подключить Faster Whisper. "
                    "Проверьте установку пакета и системных библиотек."
                ) from exc

            return FasterWhisperRecognizer(**provider_config)
