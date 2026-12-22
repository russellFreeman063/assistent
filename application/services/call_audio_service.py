import logging
from time import monotonic


logger = logging.getLogger("voice_assistant.call_audio")


class CallAudioService:
    """Управляет микрофоном, ASR и VAD во время голосового режима."""

    def __init__(
        self,
        *,
        speech,
        engine_manager,
        idle_timeout_seconds=600,
    ):
        if idle_timeout_seconds <= 0:
            raise ValueError(
                "Время бездействия должно быть больше нуля."
            )

        self.speech = speech
        self.engine_manager = engine_manager
        self.idle_timeout_seconds = idle_timeout_seconds

        self._asr_lease = None
        self._vad_lease = None

        self._active = False
        self._muted = False
        self._utterance_detected = False
        self._last_user_activity = None
        self._speech_started_pending = False

    @property
    def is_active(self):
        return self._active

    @property
    def is_muted(self):
        return self._muted

    @property
    def is_listening(self):
        return (
            self._active
            and not self._muted
            and self.speech.stream is not None
        )

    def start(self):
        """Загружает ASR и VAD и начинает постоянное прослушивание."""

        if self._active:
            raise RuntimeError(
                "Голосовой режим уже запущен."
            )

        asr_lease = None
        vad_lease = None

        asr_acquired = False
        vad_acquired = False

        try:
            asr_lease = self.engine_manager.acquire("asr")
            recognizer = asr_lease.__enter__()
            asr_acquired = True

            vad_lease = self.engine_manager.acquire("vad")
            vad = vad_lease.__enter__()
            vad_acquired = True

            self.speech.set_recognizer(
                recognizer,
                loaded=True,
            )

            self.speech.set_vad(
                vad,
                loaded=True,
            )

            started = self.speech.start_interruption_monitor()

            if not started:
                raise RuntimeError(
                    "Не удалось запустить VAD-мониторинг."
                )

        except Exception:
            logger.exception(
                "Не удалось запустить аудиосессию голосового режима."
            )

            self._cleanup_failed_start(
                asr_lease if asr_acquired else None,
                vad_lease if vad_acquired else None,
            )

            raise

        self._asr_lease = asr_lease
        self._vad_lease = vad_lease

        self._active = True
        self._muted = False
        self._utterance_detected = False
        self._utterance_detected = False
        self._speech_started_pending = False
        self._last_user_activity = monotonic()
        self._last_user_activity = monotonic()

        logger.info(
            "Аудиосессия голосового режима запущена."
        )

    def _cleanup_failed_start(self, asr_lease, vad_lease):
        """Освобождает частично созданную аудиосессию."""

        try:
            self.speech.cancel_recording()

        except Exception:
            logger.exception(
                "Ошибка остановки микрофона после неудачного запуска."
            )

        try:
            self.speech.set_recognizer(None)

        except Exception:
            logger.exception(
                "Ошибка отключения ASR после неудачного запуска."
            )

        try:
            self.speech.set_vad(None)

        except Exception:
            logger.exception(
                "Ошибка отключения VAD после неудачного запуска."
            )

        if vad_lease is not None:
            try:
                vad_lease.__exit__(None, None, None)

            except Exception:
                logger.exception(
                    "Ошибка освобождения VAD после неудачного запуска."
                )

        if asr_lease is not None:
            try:
                asr_lease.__exit__(None, None, None)

            except Exception:
                logger.exception(
                    "Ошибка освобождения ASR после неудачного запуска."
                )

    def has_speech(self):
        """Проверяет обнаружение пользовательской речи."""

        if not self.is_listening:
            return False

        detected = self.speech.has_interruption()

        if not detected:
            return False

        silence = self.speech.get_silence_duration()

        if not self._utterance_detected:
            self._utterance_detected = True
            self._speech_started_pending = True

            logger.info(
                "VAD обнаружил начало пользовательской речи."
            )

        # Обновляем активность только при продолжающейся речи.
        if silence is not None and silence < 0.5:
            self._last_user_activity = monotonic()

        return True

    def consume_speech_started(self):
        """Возвращает событие начала речи только один раз."""

        speech_started = self._speech_started_pending
        self._speech_started_pending = False

        return speech_started

    def get_silence_duration(self):
        """Возвращает длительность тишины после обнаруженной речи."""

        if not self.has_speech():
            return None

        return self.speech.get_silence_duration()

    def get_idle_duration(self):
        """Возвращает время без пользовательской голосовой активности."""

        if not self._active or self._last_user_activity is None:
            return None

        return monotonic() - self._last_user_activity

    def take_utterance(self):
        """Забирает распознанный VAD-фрагмент и возобновляет прослушивание."""

        if not self.is_listening:
            return None

        if not self.has_speech():
            return None

        audio = self.speech.stop_recording()

        self._utterance_detected = False
        self._speech_started_pending = False
        self._last_user_activity = monotonic()

        # Микрофон остаётся активным, пока включён голосовой режим.
        if not self._muted:
            started = self.speech.start_interruption_monitor()

            if not started:
                raise RuntimeError(
                    "Не удалось возобновить VAD-мониторинг."
                )

        return audio

    def recognize(self, audio):
        """Распознаёт отдельную аудиофразу через уже загруженный ASR."""

        if not self._active:
            raise RuntimeError(
                "Голосовой режим не запущен."
            )

        if audio is None:
            return None

        return self.speech.recognize_speech(audio)

    def mute(self):
        """Останавливает микрофон, не завершая голосовой режим."""

        if not self._active or self._muted:
            return False

        self.speech.cancel_recording()

        self._muted = True
        self._utterance_detected = False

        logger.info("Микрофон голосового режима отключён.")

        return True

    def unmute(self):
        """Возобновляет постоянное прослушивание."""

        if not self._active or not self._muted:
            return False

        started = self.speech.start_interruption_monitor()

        if not started:
            raise RuntimeError(
                "Не удалось возобновить VAD-мониторинг."
            )

        self._muted = False
        self._utterance_detected = False

        logger.info("Микрофон голосового режима включён.")

        return True

    def stop(self):
        """Завершает сессию и освобождает ASR и VAD."""

        if not self._active:
            return

        self._active = False
        self._muted = False
        self._utterance_detected = False
        self._last_user_activity = None

        try:
            self.speech.cancel_recording()

        except Exception:
            logger.exception(
                "Ошибка остановки микрофона голосового режима."
            )

        try:
            self.speech.set_recognizer(None)

        except Exception:
            logger.exception(
                "Ошибка отключения ASR голосового режима."
            )

        try:
            self.speech.set_vad(None)

        except Exception:
            logger.exception(
                "Ошибка отключения VAD голосового режима."
            )

        if self._vad_lease is not None:
            lease = self._vad_lease
            self._vad_lease = None

            try:
                lease.__exit__(None, None, None)

            except Exception:
                logger.exception(
                    "Ошибка освобождения VAD."
                )

        if self._asr_lease is not None:
            lease = self._asr_lease
            self._asr_lease = None

            try:
                lease.__exit__(None, None, None)

            except Exception:
                logger.exception(
                    "Ошибка освобождения ASR."
                )

        logger.info(
            "Аудиосессия голосового режима завершена."
        )