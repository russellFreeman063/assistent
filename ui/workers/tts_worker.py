import logging

from PySide6.QtCore import QThread, Signal


logger = logging.getLogger("voice_assistant.tts_worker")


class TTSWorker(QThread):
    """Выполняет синтез и воспроизведение вне GUI-потока."""

    failed = Signal(str)

    def __init__(self, tts_service, text, parent=None):
        super().__init__(parent)

        self.tts_service = tts_service
        self.text = text

    def run(self):

        try:
            self.tts_service.speak(self.text)

        except Exception as exc:
            logger.exception(
                "Не удалось озвучить сообщение ассистента."
            )

            self.failed.emit(str(exc))