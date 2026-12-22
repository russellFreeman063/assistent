import logging
import math
import queue
import threading


logger = logging.getLogger("voice_assistant.call_session")


class CallSessionService:
    """Организует непрерывный приём и распознавание фраз в режиме звонка."""

    _STOP = object()

    def __init__(
        self,
        *,
        audio_service,
        utterance_silence_seconds=1.5,
        poll_interval_seconds=0.05,
    ):
        for name, value in (
            ("utterance_silence_seconds", utterance_silence_seconds),
            ("poll_interval_seconds", poll_interval_seconds),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(
                    f"{name} должно быть положительным числом."
                )

        self.audio_service = audio_service
        self.utterance_silence_seconds = utterance_silence_seconds
        self.poll_interval_seconds = poll_interval_seconds

        self._lock = threading.RLock()
        self._audio_lock = threading.RLock()

        self._stop_event = threading.Event()
        self._shutdown_done = threading.Event()
        self._shutdown_done.set()

        self._utterance_queue = queue.Queue()

        self._monitor_thread = None
        self._recognition_thread = None
        self._on_speech_started = None

        self._active = False
        self._starting = False
        self._stopping = False

        self._on_transcript = None
        self._on_error = None
        self._on_idle_timeout = None

    @property
    def is_active(self):
        with self._lock:
            return self._active and not self._stopping

    @property
    def is_muted(self):
        with self._audio_lock:
            return self.audio_service.is_muted

    @property
    def is_listening(self):
        with self._audio_lock:
            return self.audio_service.is_listening

    def start(
        self,
        *,
        on_transcript=None,
        on_error=None,
        on_idle_timeout=None,
        on_speech_started=None,
    ):
        """Запускает аудиосессию и фоновые потоки обработки."""

        with self._lock:
            if self._active or self._starting or self._stopping:
                raise RuntimeError(
                    "Голосовая сессия уже запущена или завершается."
                )

            # Не допускаем запуск, пока предыдущий рабочий поток
            # ещё не завершился после вызова stop() из своего callback.
            previous_threads = (
                self._monitor_thread,
                self._recognition_thread,
            )

            if any(
                thread is not None and thread.is_alive()
                for thread in previous_threads
            ):
                raise RuntimeError(
                    "Предыдущая голосовая сессия ещё завершается."
                )

            self._monitor_thread = None
            self._recognition_thread = None

            self._starting = True
            self._stop_event.clear()
            self._shutdown_done.clear()
            self._utterance_queue = queue.Queue()

            self._on_transcript = on_transcript
            self._on_error = on_error
            self._on_idle_timeout = on_idle_timeout
            self._on_speech_started = on_speech_started

        try:
            # Сначала загружаем ASR/VAD и запускаем микрофон.
            with self._audio_lock:
                self.audio_service.start()

            with self._lock:
                self._active = True
                self._starting = False

                self._recognition_thread = threading.Thread(
                    target=self._recognition_loop,
                    name="CallRecognitionWorker",
                    daemon=True,
                )

                self._monitor_thread = threading.Thread(
                    target=self._monitor_loop,
                    name="CallAudioMonitor",
                    daemon=True,
                )

                recognition_thread = self._recognition_thread
                monitor_thread = self._monitor_thread

            # Сначала запускаем обработчик очереди, затем мониторинг.
            recognition_thread.start()
            monitor_thread.start()

            logger.info("Голосовая сессия запущена.")

        except Exception:
            logger.exception(
                "Не удалось запустить голосовую сессию."
            )

            self._abort_start()
            raise

    def _abort_start(self):
        """Очищает ресурсы после неудачного запуска."""

        self._stop_event.set()
        self._utterance_queue.put(self._STOP)

        current_thread = threading.current_thread()

        with self._lock:
            threads = (
                self._monitor_thread,
                self._recognition_thread,
            )

        for thread in threads:
            if (
                thread is not None
                and thread is not current_thread
                and thread.ident is not None
            ):
                thread.join()

        try:
            with self._audio_lock:
                self.audio_service.stop()

        except Exception:
            logger.exception(
                "Ошибка очистки аудиосессии после неудачного запуска."
            )

        finally:
            with self._lock:
                self._active = False
                self._starting = False
                self._stopping = False

            self._shutdown_done.set()

    def _monitor_loop(self):
        """Следит за VAD, тишиной и временем без пользовательской речи."""

        try:
            while not self._stop_event.is_set():
                speech_started = False
                audio = None
                

                with self._audio_lock:
                    if self.audio_service.is_active:

                        if self.audio_service.is_listening:
                            silence = (
                                self.audio_service.get_silence_duration()
                            )
                            speech_started = (
                                self.audio_service.consume_speech_started()
                            )

                            if (
                                silence is not None
                                and silence >= self.utterance_silence_seconds
                            ):
                                audio = self.audio_service.take_utterance()

                        idle_duration = (
                            self.audio_service.get_idle_duration()
                        )

                    else:
                        idle_duration = None

                if speech_started:
                    self._invoke_callback(
                    self._on_speech_started
                )

                if (
                    idle_duration is not None
                    and idle_duration
                    >= self.audio_service.idle_timeout_seconds
                ):
                    logger.info(
                        "Голосовая сессия завершена: "
                        "истекло время без пользовательской речи."
                    )

                    self._shutdown(reason="idle_timeout")
                    return

                if audio is not None and not self._stop_event.is_set():
                    self._utterance_queue.put(audio)

                self._stop_event.wait(
                    self.poll_interval_seconds
                )

        except Exception:
            logger.exception(
                "Ошибка мониторинга голосовой сессии."
            )

            self._notify_error(
                RuntimeError(
                    "Ошибка мониторинга голосовой сессии."
                )
            )

            self._shutdown(reason="error")

    def _recognition_loop(self):
        """Последовательно распознаёт готовые аудиофразы."""

        while True:
            audio = self._utterance_queue.get()

            if audio is self._STOP:
                return

            if self._stop_event.is_set():
                continue

            try:
                text = self.audio_service.recognize(audio)

            except Exception as exc:
                logger.exception(
                    "Ошибка распознавания фразы в голосовом режиме."
                )

                self._notify_error(exc)
                continue

            if self._stop_event.is_set():
                continue

            if not isinstance(text, str) or not text.strip():
                continue

            logger.info(
                "Голосовая фраза успешно распознана."
            )

            self._invoke_callback(
                self._on_transcript,
                text.strip(),
            )

    def _notify_error(self, error):
        self._invoke_callback(
            self._on_error,
            error,
        )

    @staticmethod
    def _invoke_callback(callback, *args):
        if callback is None:
            return

        try:
            callback(*args)

        except Exception:
            logger.exception(
                "Ошибка callback голосовой сессии."
            )

    def _discard_pending_utterances(self):
        """Удаляет фразы, которые ещё не начали распознаваться."""

        while True:
            try:
                self._utterance_queue.get_nowait()

            except queue.Empty:
                return

    def mute(self):
        """Отключает микрофон, сохраняя голосовую сессию."""

        with self._audio_lock:
            with self._lock:
                if not self._active or self._stopping:
                    return False

            return self.audio_service.mute()

    def unmute(self):
        """Возобновляет прослушивание в текущей сессии."""

        with self._audio_lock:
            with self._lock:
                if not self._active or self._stopping:
                    return False

            return self.audio_service.unmute()

    def stop(self):
        """Завершает сессию и дожидается освобождения ресурсов."""

        return self._shutdown(reason="manual")

    def _shutdown(self, *, reason):
        """Единая процедура завершения голосовой сессии."""

        current_thread = threading.current_thread()

        with self._lock:
            if not self._active and not self._stopping:
                return False

            monitor_thread = self._monitor_thread
            recognition_thread = self._recognition_thread

            if self._stopping:
                # Поток сессии не должен ждать собственного завершения.
                if current_thread in (
                    monitor_thread,
                    recognition_thread,
                ):
                    return False

                wait_for_shutdown = True

            else:
                self._stopping = True
                self._stop_event.set()
                wait_for_shutdown = False

        if wait_for_shutdown:
            self._shutdown_done.wait()
            return True

        # Сначала останавливаем мониторинг, чтобы он больше
        # не добавлял новые фразы в очередь.
        if (
            monitor_thread is not None
            and monitor_thread is not current_thread
            and monitor_thread.ident is not None
        ):
            monitor_thread.join()

        # Незаконченные фразы больше не нужны.
        self._discard_pending_utterances()
        self._utterance_queue.put(self._STOP)

        # Дожидаемся текущего распознавания, прежде чем
        # освобождать lease ASR через CallAudioService.
        if (
            recognition_thread is not None
            and recognition_thread is not current_thread
            and recognition_thread.ident is not None
        ):
            recognition_thread.join()

        try:
            with self._audio_lock:
                self.audio_service.stop()

        except Exception:
            logger.exception(
                "Ошибка завершения аудиосессии."
            )

        finally:
            with self._lock:
                self._active = False
                self._stopping = False

            self._shutdown_done.set()

        logger.info(
            "Голосовая сессия завершена. Причина: %s",
            reason,
        )

        if reason == "idle_timeout":
            self._invoke_callback(
                self._on_idle_timeout
            )

        return True