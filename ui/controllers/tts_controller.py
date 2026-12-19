import logging

from PySide6.QtCore import QObject, Slot

from ui.workers.tts_worker import TTSWorker


logger = logging.getLogger("voice_assistant.tts_controller")


class TTSController(QObject):
    """Управляет озвучиванием сообщений в интерфейсе."""

    def __init__(
        self,
        *,
        tts_service,
        message_view,
        status_callback,
        parent=None,
    ):
        super().__init__(parent)

        self.tts_service = tts_service
        self.message_view = message_view
        self.status_callback = status_callback

        self.worker = None
        self.active_message_id = None
        self.last_error = None

        self.message_view.on_speak = self.speak_message
        self.message_view.set_speech_enabled(
            self.tts_service.enabled
        )

    def speak_message(self, message_id, text):
        """Запускает озвучивание выбранного сообщения."""

        if not self.tts_service.enabled:
            self.status_callback(
                "Синтез речи отключён в настройках."
            )
            return

        if self.worker is not None:
            self.status_callback(
                "Дождитесь завершения текущего озвучивания."
            )
            return

        if not isinstance(text, str) or not text.strip():
            self.status_callback(
                "Сообщение не содержит текста для озвучивания."
            )
            return

        worker = TTSWorker(
            tts_service=self.tts_service,
            text=text,
            parent=self,
        )

        worker.failed.connect(self._on_worker_failed)
        worker.finished.connect(self._on_worker_finished)
        worker.finished.connect(worker.deleteLater)

        self.worker = worker
        self.active_message_id = message_id
        self.last_error = None

        self.message_view.set_speaking_message(message_id)

        self.status_callback("Озвучиваю сообщение...")

        worker.start()

    @Slot(str)
    def _on_worker_failed(self, error):
        self.last_error = error

        logger.error(
            "Ошибка озвучивания сообщения: %s",
            error,
        )

        self.status_callback(
            "Не удалось озвучить сообщение. "
            "Подробности доступны в журнале."
        )

    @Slot()
    def _on_worker_finished(self):
        """Сбрасывает состояние после завершения рабочего потока."""

        self.worker = None
        self.active_message_id = None

        self.message_view.set_speaking_message(None)

        if self.last_error is None:
            self.status_callback("Озвучивание завершено.")

        self.last_error = None

    def shutdown(self):
        """Останавливает и дожидается завершения озвучивания."""

        worker = self.worker

        if worker is None:
            return

        if worker.isRunning():
            logger.info(
                "Останавливаю озвучивание при закрытии приложения."
            )

            self.tts_service.stop()
            worker.wait()

        self.worker = None
        self.active_message_id = None

        self.message_view.set_speaking_message(None)