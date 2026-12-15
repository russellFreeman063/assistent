import logging


logger = logging.getLogger("voice_assistant.assistant")


class AssistantService:

    def __init__(self, speech, llm, tts):
        self.speech = speech
        self.llm = llm
        self.tts = tts

    def load_models(self, status_callback=None):
        if status_callback:
            status_callback("Загружаю Whisper...")

        self.speech.load_model()

        if status_callback:
            status_callback("Загружаю Silero TTS...")

        self.tts.load_model()

        if status_callback:
            status_callback("Все модели загружены.")

    def recognize_speech(self, audio, status_callback=None):
        if status_callback:
            status_callback("Распознаю речь...")

        return self.speech.recognize_speech(audio)

    def generate_response(
        self,
        text,
        status_callback=None,
        assistant_started_callback=None,
        token_callback=None,
        answer_completed_callback=None,
    ):
        if not text:
            return ""

        interruption_monitor_started = False

        answer_parts = []
        text_buffer = ""
        sentence_buffer = []
        first_batch_sent = False

        if status_callback:
            status_callback("Ассистент думает...")

        if assistant_started_callback:
            assistant_started_callback()

        self.tts.start_stream()

        try:
            for part in self.llm.generate(text):

                if self.llm.cancel_event.is_set():
                    self.tts.stop()
                    break

                answer_parts.append(part)

                if token_callback:
                    token_callback(part)

                for char in part:
                    text_buffer += char

                    if char in ".!?…":
                        sentence = text_buffer.strip()
                        text_buffer = ""

                        # Не передаём в TTS фрагменты без букв и цифр.
                        if not sentence or not any(
                            character.isalnum()
                            for character in sentence
                        ):
                            continue

                        if not first_batch_sent:
                            word_count = len(sentence.split())

                            if not sentence_buffer and word_count > 3:
                                ready_text = sentence
                                first_batch_sent = True

                            else:
                                sentence_buffer.append(sentence)

                                if len(sentence_buffer) < 2:
                                    continue

                                ready_text = " ".join(sentence_buffer)
                                sentence_buffer.clear()
                                first_batch_sent = True

                        else:
                            ready_text = sentence

                        if not interruption_monitor_started:
                            self.speech.start_interruption_monitor()
                            interruption_monitor_started = True

                        if status_callback:
                            status_callback("Озвучиваю ответ...")

                        self.tts.add_text(ready_text)

            remaining_text = []

            if sentence_buffer:
                remaining_text.extend(sentence_buffer)

            if text_buffer.strip():
                remaining_text.append(text_buffer.strip())

            if remaining_text and not self.llm.cancel_event.is_set():

                if not interruption_monitor_started:
                    self.speech.start_interruption_monitor()
                    interruption_monitor_started = True

                if status_callback:
                    status_callback("Озвучиваю ответ...")

                self.tts.add_text(" ".join(remaining_text))

        except Exception:
            self.tts.stop()
            raise

        finally:
            if self.llm.cancel_event.is_set():
                self.tts.stop()

            try:
                self.tts.finish_stream()

            except Exception:
                logger.exception(
                    "Ошибка потоковой озвучки. "
                    "Продолжаю обработку текстового ответа."
                )

            finally:
                if interruption_monitor_started:
                    if not self.speech.has_interruption():
                        self.speech.cancel_recording()

        answer = "".join(answer_parts).strip()

        if answer and answer_completed_callback:
            answer_completed_callback(answer)

        if self.llm.cancel_event.is_set():
            if status_callback:
                status_callback("Ответ остановлен.")
            return answer

        if not answer:
            if status_callback:
                status_callback("Ответ пустой.")
            return ""

        if status_callback:
            status_callback("Готов к работе.")

        return answer

    def cancel_response(self):
        self.llm.cancel_generation()
        self.tts.stop()