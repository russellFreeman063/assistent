import logging


logger = logging.getLogger("voice_assistant.recording")


class RecordingService:

    def __init__(self, speech, engine_manager):
        self.speech = speech
        self.engine_manager = engine_manager
        self._asr_lease = None

    def prepare_recording(self, status_callback=None):
        """Загружает ASR перед началом одиночной записи."""

        if self._asr_lease is not None:
            return

        if status_callback:
            status_callback("Загружаю Whisper...")

        asr_lease = self.engine_manager.acquire("asr")
        recognizer = asr_lease.__enter__()

        try:
            self.speech.set_recognizer(
                recognizer,
                loaded=True,
            )

            self._asr_lease = asr_lease

        except Exception:
            asr_lease.__exit__(None, None, None)
            raise

        if status_callback:
            status_callback("Готовлю микрофон...")

    def start_recording(self):
        """Начинает запись с микрофона."""

        if self._asr_lease is None:
            raise RuntimeError(
                "Сначала необходимо подготовить ASR."
            )

        try:
            self.speech.start_recording()

        except Exception:
            logger.exception(
                "Не удалось открыть микрофон. Освобождаю ASR."
            )

            self._release_asr()
            raise

    def stop_recording(self):
        """Останавливает запись и возвращает аудио."""

        try:
            audio = self.speech.stop_recording()

        except Exception:
            self._release_asr()
            raise

        # При пустой записи распознавать нечего.
        if audio is None:
            self._release_asr()

        return audio

    def recognize_speech(self, audio, status_callback=None):
        """Распознаёт записанное аудио."""

        if self._asr_lease is None:
            raise RuntimeError(
                "ASR не подготовлен для распознавания."
            )

        try:
            if status_callback:
                status_callback("Распознаю речь...")

            return self.speech.recognize_speech(audio)

        finally:
            self._release_asr()

    def cancel_recording(self):
        """Отменяет запись и освобождает ASR."""

        try:
            self.speech.cancel_recording()

        finally:
            self._release_asr()

    def _release_asr(self):
        """Освобождает ASR lease."""

        if self._asr_lease is None:
            return

        lease = self._asr_lease
        self._asr_lease = None

        try:
            self.speech.set_recognizer(None)

        finally:
            lease.__exit__(None, None, None)

    def get_silence_duration(self):
        return self.speech.get_silence_duration()

    def shutdown(self):
        """Освобождает ресурсы записи при закрытии приложения."""

        self.cancel_recording()