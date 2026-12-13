import logging

from core.logging_config import set_logging_enabled


logger = logging.getLogger("voice_assistant.settings")


class SettingsService:

    def __init__(self, store):
        self.store = store

    def initialize(self):
        """Применяет настройки при запуске приложения."""

        set_logging_enabled(
            self.store.get("diagnostics_enabled")
        )

        logger.info("Сервис настроек инициализирован")

    def get(self, key):
        return self.store.get(key)

    def update_settings(self, values):
        """Сохраняет настройки и применяет необходимые изменения."""

        previous_values = {
            key: self.store.get(key)
            for key in values
        }

        self.store.update(values)

        for key, value in values.items():

            old_value = previous_values[key]

            if old_value == value:
                continue

            if key == "diagnostics_enabled":
                continue

            logger.info("Настройка изменена: %s", key)

        old_diagnostics = previous_values.get(
            "diagnostics_enabled"
        )

        if (
            "diagnostics_enabled" in values
            and old_diagnostics != values["diagnostics_enabled"]
        ):

            new_diagnostics = values["diagnostics_enabled"]

            if old_diagnostics and not new_diagnostics:
                logger.info(
                    "Диагностическое журналирование отключается"
                )

            set_logging_enabled(new_diagnostics)

        return previous_values