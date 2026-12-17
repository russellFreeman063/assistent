import logging


from ui.theme import ThemeManager, FontManager


logger = logging.getLogger("voice_assistant.settings_controller")


class SettingsController:

    def __init__(
        self,
        *,
        settings_page,
        page_stack,
        settings_service,
        engine_configuration_service,
        hotkey_controller,
        message_view,
        ui_preferences_store,
        status_bar,
    ):
        self.settings_page = settings_page
        self.page_stack = page_stack
        self.settings_service = settings_service
        self.engine_configuration_service = engine_configuration_service
        self.hotkey_controller = hotkey_controller
        self.message_view = message_view
        self.theme_manager = ThemeManager()
        self.font_manager = FontManager()
        self.ui_preferences_store = ui_preferences_store
        self.status_bar = status_bar

        self.settings_page.save_requested.connect(
            self.save_settings
        )

    # --------------------------------------------------
    # Открытие настроек
    # --------------------------------------------------

    def open_page(self, checked=False):
        logger.info("Открытие страницы настроек")
        self.page_stack.setCurrentWidget(self.settings_page)

    # --------------------------------------------------
    # Сохранение настроек
    # --------------------------------------------------

    def save_settings(self):

        (
            hotkey,
            cancel_hotkey,
            sounds_enabled,
            diagnostics_enabled,
        ) = self.settings_page.get_values()

        ui_preferences = (
            self.settings_page.get_ui_preferences()
        )

        theme = ui_preferences["theme"]
        font_size = ui_preferences["font_size"]

        llm_configuration = (
            self.settings_page.get_llm_configuration()
        )

        asr_configuration = (
            self.settings_page.get_asr_configuration()
        )

        tts_configuration = (
            self.settings_page.get_tts_configuration()
        )

        # Старые значения для возможного отката.
        old_hotkey = self.settings_service.get("hotkey")
        old_cancel_hotkey = self.settings_service.get("cancel_hotkey")

        application_settings = {
            "hotkey": hotkey,
            "cancel_hotkey": cancel_hotkey,
            "sounds_enabled": sounds_enabled,
            "diagnostics_enabled": diagnostics_enabled,
        }

        old_application_settings = {
            key: self.settings_service.get(key)
            for key in application_settings
        }

        old_llm_configuration = (
            self.engine_configuration_service.get_llm_configuration()
        )

        old_asr_configuration = (
            self.engine_configuration_service.get_asr_configuration()
        )

        old_tts_configuration = (
            self.engine_configuration_service.get_tts_configuration()
        )

        application_settings_updated = False
        llm_updated = False
        asr_updated = False
        tts_updated = False

        # Сначала применяем горячие клавиши.
        try:
            self.hotkey_controller.update_hotkeys(
                primary_hotkey=hotkey,
                cancel_hotkey=cancel_hotkey,
            )

        except Exception as exc:

            logger.exception(
                "Не удалось изменить горячие клавиши"
            )

            self.status_bar.showMessage(
                f"Не удалось изменить горячие клавиши: {exc}"
            )

            return

        try:

            # Обновляем конфигурацию LLM.
            updated_llm_configuration = (
                self.engine_configuration_service.update_llm_configuration(
                    **llm_configuration
                )
            )

            llm_updated = True

            updated_asr_configuration = (
                self.engine_configuration_service.update_asr_configuration(
                    **asr_configuration
                )
            )

            asr_updated = True

            updated_tts_configuration = (
                self.engine_configuration_service.update_tts_configuration(
                    **tts_configuration
                )
            )

            tts_updated = True

            # Сохраняем настройки логики приложения.
            self.settings_service.update_settings(
                application_settings
            )

            application_settings_updated = True

            # Отдельно сохраняем визуальные предпочтения.
            self.ui_preferences_store.update_preferences(
                ui_preferences
            )

        except Exception as exc:

            logger.exception(
                "Не удалось сохранить настройки"
            )

            # Восстанавливаем настройки приложения.
            if application_settings_updated:
                try:
                    self.settings_service.update_settings(
                        old_application_settings
                    )

                except Exception:
                    logger.exception(
                        "Не удалось восстановить настройки приложения"
                    )

            # Восстанавливаем конфигурацию LLM.
            if llm_updated:
                try:
                    old_provider = old_llm_configuration["provider"]

                    self.engine_configuration_service.update_llm_configuration(
                        provider=old_provider,
                        provider_settings=(
                            old_llm_configuration["providers"][old_provider]
                        ),
                        enabled=old_llm_configuration["enabled"],
                    )

                except Exception:
                    logger.exception(
                        "Не удалось восстановить прежнюю конфигурацию LLM"
                    )

            # Восстанавливаем конфигурацию ASR.
            if asr_updated:
                try:
                    old_asr_provider = old_asr_configuration["provider"]

                    self.engine_configuration_service.update_asr_configuration(
                        provider=old_asr_provider,
                        provider_settings=(
                            old_asr_configuration["providers"][old_asr_provider]
                        ),
                        enabled=old_asr_configuration["enabled"],
                    )

                except Exception:
                    logger.exception(
                        "Не удалось восстановить прежнюю конфигурацию ASR"
                    )

            # Восстанавливаем конфигурацию TTS.
            if tts_updated:
                try:
                    old_tts_provider = old_tts_configuration["provider"]

                    self.engine_configuration_service.update_tts_configuration(
                        provider=old_tts_provider,
                        provider_settings=(
                            old_tts_configuration["providers"][old_tts_provider]
                        ),
                        enabled=old_tts_configuration["enabled"],
                    )

                except Exception:
                    logger.exception(
                        "Не удалось восстановить прежнюю конфигурацию TTS"
                    )

            # Возвращаем прежние горячие клавиши.
            try:
                self.hotkey_controller.update_hotkeys(
                    primary_hotkey=old_hotkey,
                    cancel_hotkey=old_cancel_hotkey,
                )

            except Exception:
                logger.exception(
                    "Не удалось восстановить прежние горячие клавиши"
                )

            self.status_bar.showMessage(
                f"Не удалось сохранить настройки: {exc}"
            )

            return

        self.apply_theme(theme, font_size)

        logger.info("Настройки успешно сохранены")

        changed_engines = []

        if old_llm_configuration != updated_llm_configuration:
            changed_engines.append("LLM")

        if old_asr_configuration != updated_asr_configuration:
            changed_engines.append("Whisper")

        if old_tts_configuration != updated_tts_configuration:
            changed_engines.append("TTS")

        if changed_engines:
            engines = " и ".join(changed_engines)

            self.status_bar.showMessage(
                f"Настройки сохранены. Изменения {engines} "
                "вступят в силу после перезапуска приложения."
            )
        else:
            self.status_bar.showMessage("Настройки сохранены.") 

    # --------------------------------------------------
    # Применение темы
    # --------------------------------------------------

    def apply_theme(self, theme=None, font_size=None):

        if theme is None:
            theme = self.ui_preferences_store.get("theme")

        if font_size is None:
            font_size = self.ui_preferences_store.get("font_size")

        theme = self.theme_manager.normalize_theme(theme)
        font_size = self.font_manager.normalize_size(font_size)

        self.theme_manager.apply(
            theme=theme,
            font_size=font_size,
            font_family=self.font_manager.family,
        )

        self.font_manager.apply(
            font_size,
            message_view=self.message_view,
        )