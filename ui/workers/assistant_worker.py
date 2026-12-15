
import logging

from PySide6.QtCore import QThread, Signal

logger = logging.getLogger("voice_assistant.worker")


class AssistantWorker(QThread):

    status = Signal(str)
    transcript = Signal(str)
    assistant_started = Signal()
    token = Signal(str)
    answer_completed = Signal(str)
    error = Signal(str)
    title_generated = Signal(str, str)
    recording_prepared = Signal()

    def __init__(
        self,
        service,
        recording_service,
        conversation_service,
        chat_id,
        mode,
        audio=None,
        text=None,
    ):
        super().__init__()

        self.service = service
        self.recording_service = recording_service
        self.conversation_service = conversation_service
        self.chat_id = chat_id
        self.mode = mode
        self.audio = audio
        self.text = text

    def run(self):

        try:
            if self.isInterruptionRequested():
                return

            # Подготовка движков для записи
            if self.mode == "prepare_recording":

                logger.info("Начата подготовка записи")

                self.recording_service.prepare_recording(
                    status_callback=self.status.emit
                )

                if self.isInterruptionRequested():
                    self.recording_service.cancel_recording()
                    return

                logger.info("Движки записи готовы")
                self.recording_prepared.emit()
                return

            # Загрузка моделей
            if self.mode == "load":

                logger.info("Начата загрузка моделей")

                self.service.load_models(
                    status_callback=self.status.emit
                )

                logger.info("Все модели успешно загружены")
                return

            # Распознавание речи
            if self.mode == "voice":

                logger.info("Начато выполнение голосового запроса")

                self.text = self.recording_service.recognize_speech(
                    self.audio,
                    status_callback=self.status.emit
                )

                # Не продолжаем после закрытия приложения.
                if self.isInterruptionRequested():
                    logger.info(
                        "Запрос прерван после распознавания речи"
                    )
                    return

                if not self.text:
                    logger.info("Голосовой запрос: речь не распознана")
                    self.status.emit("Речь не распознана.")
                    return

                saved_message = self.conversation_service.add_user_message(
                    self.chat_id,
                    self.text
                )

                if saved_message is None:
                    raise RuntimeError(
                        "Не удалось сохранить распознанное сообщение."
                    )

                self.transcript.emit(self.text)

                logger.info("Распознавание голосового запроса завершено")

            # Проверяем прерывание перед генерацией.
            if self.isInterruptionRequested():
                return

            if not self.text:
                return

            # Создаём название до основной генерации ответа.
            # Для уже названных чатов метод сразу вернёт None.
            if self.isInterruptionRequested():
                return

            title = self.conversation_service.generate_title_if_needed(
                self.chat_id
            )

            if title:
                self.title_generated.emit(
                    self.chat_id,
                    title
                )

            if self.isInterruptionRequested():
                return

            # Генерация ответа
            logger.info("Начата генерация ответа ассистента")

            self.service.generate_response(
                text=self.text,
                status_callback=self.status.emit,
                assistant_started_callback=self.assistant_started.emit,
                token_callback=self.token.emit,
                answer_completed_callback=self.answer_completed.emit,
            )

            logger.info("Обработка запроса завершена")

        except Exception as exc:
            logger.exception(
                "Критическая ошибка рабочего потока AssistantWorker"
            )

            self.error.emit(str(exc))
