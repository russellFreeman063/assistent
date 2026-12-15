
import logging

from PySide6.QtCore import QObject, Slot

from ui.workers.assistant_worker import AssistantWorker


logger = logging.getLogger("voice_assistant.worker_controller")


class AssistantWorkerController(QObject):

    def __init__(self, service, conversation_service, recording_service, parent=None):
        super().__init__(parent)

        self.service = service
        self.conversation_service = conversation_service
        self.recording_service = recording_service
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
        title_callback,
        recording_prepared_callback,
        chat_id,
        audio=None,
        text=None,
        thinking: bool | None = None,
    ):
        """Создаёт и запускает рабочий поток."""

        if self.worker is not None:
            raise RuntimeError(
                "Предыдущий рабочий поток ещё не освобождён."
            )

        worker = AssistantWorker(
            service=self.service,
            recording_service=self.recording_service,
            conversation_service=self.conversation_service,
            chat_id=chat_id,
            mode=mode,
            audio=audio,
            text=text,
            thinking=thinking,
        )

        worker.status.connect(status_callback)
        worker.transcript.connect(transcript_callback)
        worker.assistant_started.connect(assistant_started_callback)
        worker.token.connect(token_callback)
        worker.answer_completed.connect(answer_completed_callback)
        worker.error.connect(error_callback)
        worker.finished.connect(self._on_worker_finished)
        worker.title_generated.connect(title_callback)

        if recording_prepared_callback is not None:
            worker.recording_prepared.connect(
                recording_prepared_callback
            )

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

            if worker.mode != "prepare_recording":

                try:
                    self.service.cancel_response()

                except Exception:
                    logger.exception(
                        "Ошибка отмены генерации ответа"
                    )

                try:
                    self.conversation_service.cancel_title_generation()

                except Exception:
                    logger.exception(
                        "Ошибка отмены генерации названия"
                    )

            worker.wait()

        if worker.mode == "prepare_recording":
            try:
                self.recording_service.cancel_recording()
            except Exception:
                logger.exception(
                    "Ошибка освобождения движков записи при закрытии"
                )

        self.worker = None
        self.finished_callback = None

        logger.info("Рабочий поток остановлен")
