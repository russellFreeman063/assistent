
import logging

from PySide6.QtCore import QObject, Slot

from ui.workers.assistant_worker import AssistantWorker


logger = logging.getLogger("voice_assistant.worker_controller")


class AssistantWorkerController(QObject):

    def __init__(self, service, parent=None):
        super().__init__(parent)

        self.service = service
        self.worker = None
        self.finished_callback = None

    def start(
        self,
        mode,
        status_callback,
        transcript_callback,
        assistant_started_callback,
        token_callback,
        answer_completed_callback,
        error_callback,
        finished_callback,
        audio=None,
        text=None,
    ):
        """Создаёт и запускает рабочий поток."""

        if self.worker is not None:
            raise RuntimeError(
                "Предыдущий рабочий поток ещё не освобождён."
            )

        worker = AssistantWorker(
            service=self.service,
            mode=mode,
            audio=audio,
            text=text,
        )

        worker.status.connect(status_callback)
        worker.transcript.connect(transcript_callback)
        worker.assistant_started.connect(assistant_started_callback)
        worker.token.connect(token_callback)
        worker.answer_completed.connect(answer_completed_callback)
        worker.error.connect(error_callback)
        worker.finished.connect(self._on_worker_finished)

        self.worker = worker
        self.finished_callback = finished_callback

        worker.start()

        logger.info(
            "Запущен рабочий поток. Режим: %s",
            mode
        )

    @Slot()
    def _on_worker_finished(self):
        """Освобождает завершившийся поток и сообщает об этом окну."""

        worker = self.worker
        self.worker = None

        callback = self.finished_callback
        self.finished_callback = None

        logger.info("Рабочий поток освобождён")

        if callback is not None:
            callback()

    def shutdown(self):
        """Останавливает активный поток и дожидается его завершения."""

        worker = self.worker

        if worker is None:
            return

        if worker.isRunning():

            logger.info("Начинается остановка рабочего потока")

            worker.requestInterruption()

            try:
                if worker.mode != "load":
                    self.service.cancel_response()

            finally:
                worker.wait()

        self.worker = None
        self.finished_callback = None

        logger.info("Рабочий поток остановлен")
