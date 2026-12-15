import logging


logger = logging.getLogger("voice_assistant.recording")


class RecordingService:

    def __init__(self, speech, engine_manager=None):
        self.speech = speech
        self.engine_manager = engine_manager

        # Удерживаем ссылки на активные leases.
        self._asr_lease = None
        self._vad_lease = None

    def prepare_recording(self, status_callback=None):
        """
        Подготавливает ASR и VAD перед началом записи.

        ASR обязателен для распознавания.
        VAD необязателен: без него запись всё равно возможна.
        """

        if self.engine_manager is None:
            # Не загружаем движки повторно, если они уже готовы.
            if not self.speech.recognizer_loaded:
                if status_callback:
                    status_callback("Загружаю ASR и VAD...")

                self.speech.load_model()

            if not self.speech.recognizer_loaded:
                raise RuntimeError(
                    "ASR отключён или не удалось загрузить модель."
                )

            return

        if self._asr_lease is not None:
            return

        # ASR
        if status_callback:
            status_callback("Загружаю Whisper...")

        asr_lease = self.engine_manager.acquire("asr")
        recognizer = asr_lease.__enter__()

        try:
            self._asr_lease = asr_lease
            self.speech.set_recognizer(
                recognizer,
                loaded=True,
            )

        except Exception:
            asr_lease.__exit__(None, None, None)
            self._asr_lease = None
            raise

        # VAD
        vad_status = self.engine_manager.get_status("vad")

        if not vad_status["enabled"]:
            self.speech.set_vad(None)
            logger.info("VAD отключён")

        else:
            try:
                if status_callback:
                    status_callback("Загружаю VAD...")

                vad_lease = self.engine_manager.acquire("vad")
                vad = vad_lease.__enter__()

                self._vad_lease = vad_lease

                self.speech.set_vad(
                    vad,
                    loaded=True,
                )

            except Exception:
                logger.exception(
                    "Не удалось загрузить VAD. "
                    "Запись продолжится без VAD."
                )

                self._release_vad()

        if status_callback:
            status_callback("Готовлю микрофон...")

    def start_recording(self):
        """Начинает запись с микрофона."""

        if (
            self.engine_manager is not None
            and self._asr_lease is None
        ):
            raise RuntimeError(
                "Сначала необходимо подготовить ASR."
            )

        self.speech.start_recording()

    def stop_recording(self):
        """Останавливает запись и возвращает аудио."""

        audio = self.speech.stop_recording()

        if self.engine_manager is not None:
            # VAD больше не нужен после завершения записи.
            self._release_vad()

            # Если аудио нет, распознавание не понадобится.
            if audio is None:
                self._release_asr()

        return audio

    def recognize_speech(self, audio, status_callback=None):
        """Распознаёт записанное аудио и освобождает ASR lease."""

        try:
            if status_callback:
                status_callback("Распознаю речь...")

            return self.speech.recognize_speech(audio)

        finally:
            if self.engine_manager is not None:
                self._release_asr()

    def cancel_recording(self):
        """Отменяет запись и освобождает используемые движки."""

        try:
            self.speech.cancel_recording()

        finally:
            if self.engine_manager is not None:
                self._release_vad()
                self._release_asr()

    def _release_asr(self):
        """Освобождает ASR после завершения распознавания."""

        if self._asr_lease is None:
            return

        self.speech.set_recognizer(None)

        lease = self._asr_lease
        self._asr_lease = None

        lease.__exit__(None, None, None)

    def _release_vad(self):
        """Освобождает VAD после завершения использования."""

        if self._vad_lease is None:
            return

        self.speech.set_vad(None)

        lease = self._vad_lease
        self._vad_lease = None

        lease.__exit__(None, None, None)

    def get_silence_duration(self):
        return self.speech.get_silence_duration()

    def start_interruption_monitor(self):
        self.speech.start_interruption_monitor()

    def has_interruption(self):
        return self.speech.has_interruption()

    def shutdown(self):
        """Освобождает ресурсы записи при закрытии приложения."""

        self.cancel_recording()
