
import logging

from core.hotkeys import GlobalHotkey
from ui.controllers.hotkey_filter import HotkeyEventFilter


logger = logging.getLogger("voice_assistant.ui.hotkeys")


class HotkeyController:

    def __init__(
        self,
        application,
        recording_callback,
        cancel_callback,
    ):
        if application is None:
            raise RuntimeError("Экземпляр QApplication не найден.")

        self.application = application

        self.hotkey = GlobalHotkey(recording_callback)
        self.hotkey.cancel_callback = cancel_callback

        self.event_filter = HotkeyEventFilter(self.hotkey)

        self.primary_hotkey = None
        self.cancel_hotkey = None
        self.closed = False

        self.application.installNativeEventFilter(
            self.event_filter
        )

    def _register_pair(self, primary_hotkey, cancel_hotkey):
        self.hotkey.register_from_settings(primary_hotkey)
        self.hotkey.register_cancel(cancel_hotkey)

    def register_from_settings(self, primary_hotkey, cancel_hotkey):
        """Первичная регистрация горячих клавиш."""

        if self.closed:
            raise RuntimeError("Контроллер горячих клавиш уже закрыт.")

        self.hotkey.unregister()

        try:
            self._register_pair(primary_hotkey, cancel_hotkey)

        except Exception:
            self.hotkey.unregister()
            raise

        self.primary_hotkey = primary_hotkey
        self.cancel_hotkey = cancel_hotkey

        logger.info("Горячие клавиши зарегистрированы")

    def update_hotkeys(self, primary_hotkey, cancel_hotkey):
        """Обновляет горячие клавиши с восстановлением прежних при ошибке."""

        if self.closed:
            raise RuntimeError("Контроллер горячих клавиш уже закрыт.")

        old_primary = self.primary_hotkey
        old_cancel = self.cancel_hotkey

        self.hotkey.unregister()

        try:
            self._register_pair(primary_hotkey, cancel_hotkey)

        except Exception as exc:
            self.hotkey.unregister()

            if old_primary is not None and old_cancel is not None:
                try:
                    self._register_pair(old_primary, old_cancel)

                    logger.info(
                        "Предыдущие горячие клавиши восстановлены"
                    )

                except Exception as restore_exc:
                    self.hotkey.unregister()

                    self.primary_hotkey = None
                    self.cancel_hotkey = None

                    raise RuntimeError(
                        f"Не удалось зарегистрировать новые горячие клавиши: "
                        f"{exc}. Также не удалось восстановить предыдущие: "
                        f"{restore_exc}"
                    ) from restore_exc

            raise

        self.primary_hotkey = primary_hotkey
        self.cancel_hotkey = cancel_hotkey

        logger.info("Горячие клавиши успешно обновлены")

    def close(self):
        """Освобождает горячие клавиши и снимает Qt-фильтр."""

        if self.closed:
            return

        self.hotkey.unregister()

        self.application.removeNativeEventFilter(
            self.event_filter
        )

        self.closed = True

        logger.info("Контроллер горячих клавиш остановлен")
