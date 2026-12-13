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

    def __init__(
        self,
        speech,
        llm,
        tts,
        mode,
        audio=None,
        text=None,
        service=None
    ):
        super().__init__()

        self.speech = speech
        self.llm = llm
        self.tts = tts
        self.service = service

        self.mode = mode
        self.audio = audio
        self.text = text

    def run(self):

        try:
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

                self.text = self.service.recognize_speech(
                    self.audio,
                    status_callback=self.status.emit
                )

                if not self.text:
                    logger.info("Голосовой запрос: речь не распознана")
                    self.status.emit("Речь не распознана.")
                    return

                self.transcript.emit(self.text)

                logger.info("Распознавание голосового запроса завершено")

            if not self.text:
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