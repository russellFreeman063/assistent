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
        text=None
    ):
        super().__init__()

        self.speech = speech
        self.llm = llm
        self.tts = tts

        self.mode = mode
        self.audio = audio
        self.text = text

    def run(self):

        stream_started = False
        interruption_monitor_started = False

        try:
            # Загрузка моделей
            if self.mode == "load":

                logger.info("Начата загрузка моделей")

                self.status.emit("Загружаю Whisper...")
                self.speech.load_model()

                self.status.emit("Загружаю Silero TTS...")
                self.tts.load_model()

                self.status.emit("Все модели загружены.")

                logger.info("Все модели успешно загружены")
                return

            # Распознавание речи
            if self.mode == "voice":

                logger.info("Начато выполнение голосового запроса")

                self.status.emit("Распознаю речь...")

                self.text = self.speech.recognize_speech(
                    self.audio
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

            self.status.emit("Ассистент думает...")
            self.assistant_started.emit()

            answer_parts = []
            text_buffer = ""
            sentence_buffer = []
            first_batch_sent = False

            self.tts.start_stream()
            stream_started = True

            logger.info("Потоковая озвучка ответа запущена")

            try:
                for part in self.llm.generate(self.text):

                    if self.llm.cancel_event.is_set():
                        self.tts.stop()
                        break

                    answer_parts.append(part)
                    self.token.emit(part)

                    # Накапливаем текст до конца предложения
                    for char in part:

                        text_buffer += char

                        if char in ".!?…":

                            sentence = text_buffer.strip()
                            text_buffer = ""

                            if not sentence:
                                continue

                            if not first_batch_sent:
                                word_count = len(sentence.split())
                                # Длинное первое предложение читаем сразу
                                if not sentence_buffer and word_count > 3:
                                    ready_text = sentence
                                    first_batch_sent = True

                                else:
                                    # Короткое первое предложение ждёт второе
                                    sentence_buffer.append(sentence)

                                    if len(sentence_buffer) < 2:
                                        continue

                                    ready_text = " ".join(sentence_buffer)
                                    sentence_buffer.clear()
                                    first_batch_sent = True

                            else:

                                # Последующие предложения читаем отдельно
                                ready_text = sentence

                            if not interruption_monitor_started:
                                self.speech.start_interruption_monitor()
                                interruption_monitor_started = True

                            self.status.emit("Озвучиваю ответ...")
                            self.tts.add_text(ready_text)

                # Передаём оставшийся текст после завершения генерации
                remaining_text = []

                if sentence_buffer:
                    remaining_text.extend(sentence_buffer)

                if text_buffer.strip():
                    remaining_text.append(text_buffer.strip())

                if (
                    remaining_text
                    and not self.llm.cancel_event.is_set()
                ):

                    if not interruption_monitor_started:
                        self.speech.start_interruption_monitor()
                        interruption_monitor_started = True

                    self.status.emit("Озвучиваю ответ...")
                    self.tts.add_text(" ".join(remaining_text))

            except Exception:
                self.tts.stop()
                raise

            finally:
                if self.llm.cancel_event.is_set():
                    self.tts.stop()
                try:
                    self.tts.finish_stream()
                finally:
                    stream_started = False
                    if interruption_monitor_started:
                        if self.speech.has_interruption():
                            logger.info(
                                "Голосовое прерывание обнаружено: "
                                "сохраняю аудиозапись"
                            )
                        else:
                            self.speech.cancel_recording()

            answer = "".join(answer_parts).strip()

            # Отменённый ответ не сохраняем
            if self.llm.cancel_event.is_set():
                logger.info("Выполнение ответа остановлено пользователем")
                self.status.emit("Ответ остановлен.")
                return

            if not answer:
                self.status.emit("Ответ пустой.")
                return

            # Сохраняем полный ответ после генерации
            self.answer_completed.emit(answer)

            logger.info("Ответ ассистента успешно сгенерирован")

            self.status.emit("Готов к работе.")

        except Exception as exc:
            logger.exception("Критическая ошибка рабочего потока AssistantWorker")

            if stream_started:
                self.tts.stop()

            self.error.emit(str(exc))
