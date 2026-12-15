import logging

from PySide6.QtCore import QObject, Signal

from ui.controllers.assistant_worker_controller import (
    AssistantWorkerController,
)


logger = logging.getLogger("voice_assistant.application_controller")


class ApplicationController(QObject):

    status = Signal(str)
    transcript = Signal(str)
    assistant_started = Signal()
    token = Signal(str)
    answer_completed = Signal(str)
    error = Signal(str)
    title_generated = Signal(str, str)
    recording_prepared = Signal()
    worker_finished = Signal()
    busy_changed = Signal(bool)

    def __init__(
        self,
        *,
        assistant_service,
        conversation_service,
        recording_service,
        parent=None,
    ):
        super().__init__(parent)

        self.conversation_service = conversation_service
        self._busy = False

        self.worker_controller = AssistantWorkerController(
            service=assistant_service,
            conversation_service=conversation_service,
            recording_service=recording_service,
            parent=self,
        )

    @property
    def busy(self):
        return self._busy

    def start_worker(
        self,
        *,
        mode,
        chat_id,
        audio=None,
        text=None,
        thinking=None,
    ):
        """Подготавливает запрос и запускает рабочий поток."""

        if self._busy:
            return False

        # Восстанавливаем контекст выбранного чата.
        if mode in ("text", "voice"):

            try:
                self.conversation_service.prepare_generation(
                    chat_id=chat_id,
                    pending_user_text=(
                        text if mode == "text" else None
                    ),
                )

            except Exception as exc:

                logger.exception(
                    "Не удалось подготовить контекст диалога"
                )

                self.status.emit(
                    f"Ошибка подготовки диалога: {exc}"
                )

                return False

        self._set_busy(True)

        try:
            self.worker_controller.start(
                mode=mode,
                audio=audio,
                text=text,
                status_callback=self.status.emit,
                transcript_callback=self.transcript.emit,
                assistant_started_callback=self.assistant_started.emit,
                token_callback=self.token.emit,
                answer_completed_callback=self.answer_completed.emit,
                error_callback=self.error.emit,
                finished_callback=self._on_worker_finished,
                title_callback=self.title_generated.emit,
                recording_prepared_callback=self.recording_prepared.emit,
                chat_id=chat_id,
                thinking=thinking,
            )

        except Exception as exc:

            logger.exception(
                "Не удалось запустить рабочий поток"
            )

            self._set_busy(False)
            self.error.emit(str(exc))

            return False

        return True

    def _set_busy(self, busy):
        if self._busy == busy:
            return

        self._busy = busy
        self.busy_changed.emit(busy)

    def _on_worker_finished(self):
        """Обрабатывает завершение общего рабочего потока."""

        logger.info("Рабочий поток завершён")

        self._set_busy(False)
        self.worker_finished.emit()

    def shutdown(self):
        """Останавливает рабочий поток."""

        self.worker_controller.shutdown()