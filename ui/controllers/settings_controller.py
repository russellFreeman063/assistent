import logging

from PySide6.QtGui import QColor, QPalette, QFont
from PySide6.QtWidgets import QApplication

from ui.theme import build_stylesheet
from ui.preferences.defaults import DEFAULT_UI_PREFERENCES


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

        application_settings_updated = False
        llm_updated = False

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

        if old_llm_configuration != updated_llm_configuration:
            self.status_bar.showMessage(
                "Настройки сохранены. Перезапустите приложение "
                "для применения изменений LLM."
            )
        else:
            self.status_bar.showMessage("Настройки сохранены.")

    # --------------------------------------------------
    # Применение темы
    # --------------------------------------------------

    def apply_theme(self, theme=None, font_size=None):

        app = QApplication.instance()

        if theme is None:
            theme = self.ui_preferences_store.get("theme")

        if font_size is None:
            font_size = self.ui_preferences_store.get("font_size")

        if theme not in ("dark", "light"):
            theme = "dark"

        try:
            font_size = int(font_size)
        except (TypeError, ValueError):
            font_size = 14

        font_size = max(11, min(font_size, 22))

        if theme == "dark":
            colors = {
                "window": "#1e1f22",
                "panel": "#313338",
                "input": "#383a40",
                "button": "#404249",
                "text": "#f2f3f5",
                "muted": "#b5bac1",
                "accent": "#5865f2",
            }
        else:
            colors = {
                "window": "#f5f6f8",
                "panel": "#ffffff",
                "input": "#ffffff",
                "button": "#e3e5e8",
                "text": "#25272c",
                "muted": "#626a73",
                "accent": "#5865f2",
            }

        palette = QPalette()

        palette.setColor(
            QPalette.ColorRole.Window,
            QColor(colors["window"])
        )

        palette.setColor(
            QPalette.ColorRole.WindowText,
            QColor(colors["text"])
        )

        palette.setColor(
            QPalette.ColorRole.Base,
            QColor(colors["input"])
        )

        palette.setColor(
            QPalette.ColorRole.AlternateBase,
            QColor(colors["panel"])
        )

        palette.setColor(
            QPalette.ColorRole.Text,
            QColor(colors["text"])
        )

        palette.setColor(
            QPalette.ColorRole.Button,
            QColor(colors["button"])
        )

        palette.setColor(
            QPalette.ColorRole.ButtonText,
            QColor(colors["text"])
        )

        palette.setColor(
            QPalette.ColorRole.Highlight,
            QColor(colors["accent"])
        )

        palette.setColor(
            QPalette.ColorRole.HighlightedText,
            QColor("#ffffff")
        )

        palette.setColor(
            QPalette.ColorRole.ToolTipBase,
            QColor(colors["panel"])
        )

        palette.setColor(
            QPalette.ColorRole.ToolTipText,
            QColor(colors["text"])
        )

        app.setStyle("Fusion")
        app.setPalette(palette)

        stylesheet = build_stylesheet(
            theme=theme,
            font_size=font_size,
        )

        app.setStyleSheet(stylesheet)

        font = QFont("Segoe UI")
        font.setPointSize(font_size)

        app.setFont(font)
        self.message_view.setFont(font)