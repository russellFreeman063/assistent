import logging
import queue
import threading

logger = logging.getLogger("voice_assistant.call_conversation")


class CallConversationService:
    """Связывает распознавание речи, историю чата, LLM и TTS."""

    _STOP = object()

    def __init__(
        self,
        *,
        call_session_service,
        conversation_service,
        assistant_service,
        tts_service,
    ):
        self.call_session_service = call_session_service
        self.conversation_service = conversation_service
        self.assistant_service = assistant_service
        self.tts_service = tts_service

        self._lock = threading.RLock()

        self._stop_event = threading.Event()
        self._shutdown_done = threading.Event()
        self._shutdown_done.set()

        self._transcript_queue = queue.Queue()
        self._generation_thread = None

        self._chat_id = None

        self._active = False
        self._starting = False
        self._stopping = False

        self._thinking = None

        self._on_user_message = None
        self._on_token = None
        self._on_answer = None
        self._on_status = None
        self._on_error = None
        self._on_title = None

    @property
    def is_active(self):
        with self._lock:
            return self._active and not self._stopping

    @property
    def chat_id(self):
        with self._lock:
            return self._chat_id

    def start(
        self,
        chat_id,
        *,
        thinking=None,
        on_user_message=None,
        on_token=None,
        on_answer=None,
        on_status=None,
        on_error=None,
        on_title=None,
    ):
        """Запускает голосовой диалог с выбранным чатом."""

        if not isinstance(chat_id, str) or not chat_id.strip():
            raise ValueError("Необходимо указать ID диалога.")

        with self._lock:
            if self._active or self._starting or self._stopping:
                raise RuntimeError(
                    "Голосовой диалог уже запущен или завершается."
                )

            if (
                self._generation_thread is not None
                and self._generation_thread.is_alive()
            ):
                raise RuntimeError(
                    "Предыдущая генерация ещё завершается."
                )

            self._starting = True
            self._stop_event.clear()
            self._shutdown_done.clear()
            self._transcript_queue = queue.Queue()

            self._chat_id = chat_id
            self._thinking = thinking

            self._on_user_message = on_user_message
            self._on_token = on_token
            self._on_answer = on_answer
            self._on_status = on_status
            self._on_error = on_error
            self._on_title = on_title

        worker_started = False

        try:
            chat = self.conversation_service.select_chat(chat_id)

            if chat is None:
                raise ValueError("Выбранный диалог не найден.")

            with self._lock:
                self._active = True
                self._starting = False

                self._generation_thread = threading.Thread(
                    target=self._generation_loop,
                    name="CallConversationWorker",
                    daemon=True,
                )

                worker = self._generation_thread

            worker.start()
            worker_started = True

            self.call_session_service.start(
                on_transcript=self._on_transcript,
                on_error=self._on_session_error,
                on_idle_timeout=self._on_idle_timeout,
            )

            logger.info(
                "Голосовой диалог запущен. Chat ID: %s",
                chat_id,
            )

            self._notify(
                self._on_status,
                "Голосовой диалог запущен.",
            )

        except Exception:
            logger.exception(
                "Не удалось запустить голосовой диалог."
            )

            self._stop_event.set()

            try:
                self.call_session_service.stop()

            except Exception:
                logger.exception(
                    "Ошибка очистки аудиосессии после неудачного запуска."
                )

            self._transcript_queue.put(self._STOP)

            if worker_started:
                worker.join()

            with self._lock:
                self._active = False
                self._starting = False
                self._stopping = False
                self._chat_id = None

            self._shutdown_done.set()
            raise

    def _on_transcript(self, text):
        """Принимает распознанную фразу от CallSessionService."""

        if not isinstance(text, str) or not text.strip():
            return

        with self._lock:
            if not self._active or self._stopping:
                return

            self._transcript_queue.put(text.strip())

    def _generation_loop(self):
        """Последовательно обрабатывает распознанные фразы."""

        while True:
            text = self._transcript_queue.get()

            if text is self._STOP:
                return

            if self._stop_event.is_set():
                continue

            try:
                self._process_transcript(text)

            except Exception as exc:
                logger.exception(
                    "Ошибка обработки голосового запроса."
                )

                self._notify(self._on_error, exc)

    def _process_transcript(self, text):
        """Сохраняет запрос и выполняет генерацию ответа."""

        if self._stop_event.is_set():
            return

        chat_id = self.chat_id

        if chat_id is None:
            return

        # Сохраняем пользовательскую фразу до генерации.
        saved_message = self.conversation_service.add_user_message(
            chat_id,
            text,
        )

        if saved_message is None:
            raise RuntimeError(
                "Не удалось сохранить распознанное сообщение."
            )

        logger.info(
            "Распознанная фраза сохранена в истории чата."
        )

        self._notify(
            self._on_user_message,
            text,
        )

        if self._stop_event.is_set():
            return

        # Сохраняем существующее поведение автоматического названия чата.
        title = self.conversation_service.generate_title_if_needed(
            chat_id
        )

        if title:
            self._notify(self._on_title, title)

        if self._stop_event.is_set():
            return

        self.conversation_service.prepare_generation(
            chat_id,
            pending_user_text=text,
        )

        tts_session = None

        # Отказ или ошибка TTS не должны прерывать генерацию текста.
        if self.tts_service.enabled:

            try:
                tts_session = self.tts_service.start_stream()

            except Exception as exc:
                logger.exception(
                    "Не удалось запустить потоковую озвучку ответа."
                )

                self._notify(self._on_error, exc)

        def token_callback(token):
            nonlocal tts_session

            # Передаём токены в TTS по мере генерации.
            if tts_session is not None:

                try:
                    accepted = tts_session.feed(token)

                    if not accepted:
                        tts_session = None

                except Exception as exc:
                    logger.exception(
                        "Ошибка передачи токена в TTS."
                    )

                    try:
                        tts_session.stop()

                    except Exception:
                        logger.exception(
                            "Ошибка остановки TTS после сбоя."
                        )

                    tts_session = None

                    self._notify(self._on_error, exc)

            self._notify(self._on_token, token)

        def answer_completed_callback(answer):
            if not answer:
                return

            saved_answer = (
                self.conversation_service.add_assistant_message(
                    chat_id,
                    answer,
                )
            )

            if saved_answer is None:
                raise RuntimeError(
                    "Не удалось сохранить ответ ассистента."
                )

            logger.info(
                "Ответ ассистента сохранён в истории чата."
            )

            self._notify(self._on_answer, answer)

        try:
            self.assistant_service.generate_response(
                text=text,
                status_callback=lambda status: self._notify(
                    self._on_status,
                    status,
                ),
                token_callback=token_callback,
                answer_completed_callback=answer_completed_callback,
                thinking=self._thinking,
            )

        finally:
            # Следующий запрос не обрабатывается, пока TTS
            # не закончит воспроизведение или не завершит остановку.
            if tts_session is not None:

                try:
                    tts_session.finish()

                except Exception as exc:
                    logger.exception(
                        "Ошибка завершения потоковой озвучки."
                    )

                    self._notify(self._on_error, exc)

    def _on_session_error(self, error):
        """Получает ошибки аудиосессии и распознавания."""

        logger.error(
            "Ошибка аудиосессии голосового режима: %s",
            error,
        )

        self._notify(self._on_error, error)

    def _on_idle_timeout(self):
        """Обрабатывает автоматическое завершение аудиосессии."""

        self._notify(
            self._on_status,
            "Голосовой диалог завершён из-за бездействия.",
        )

        self.stop()

    def _notify(self, callback, *args):
        if callback is None:
            return

        try:
            callback(*args)

        except Exception:
            logger.exception(
                "Ошибка callback голосового диалога."
            )

    def mute(self):
        """Отключает микрофон, не завершая диалог."""

        if not self.is_active:
            return False

        return self.call_session_service.mute()

    def unmute(self):
        """Возобновляет прослушивание."""

        if not self.is_active:
            return False

        return self.call_session_service.unmute()

    @property
    def is_muted(self):
        return self.call_session_service.is_muted

    def stop(self):
        """Завершает голосовой диалог и дожидается рабочих потоков."""

        current_thread = threading.current_thread()

        with self._lock:
            if not self._active and not self._starting and not self._stopping:
                return False

            if self._stopping:
                wait_for_shutdown = (
                    current_thread is not self._generation_thread
                )

                if not wait_for_shutdown:
                    return False

            else:
                self._stopping = True
                self._active = False
                self._stop_event.set()
                wait_for_shutdown = False

                worker = self._generation_thread

        if wait_for_shutdown:
            self._shutdown_done.wait()
            return True

        # Сначала останавливаем текущую генерацию и TTS.
        try:
            self.assistant_service.cancel_response()

        except Exception:
            logger.exception(
                "Ошибка отмены генерации при завершении звонка."
            )

        try:
            self.tts_service.stop()

        except Exception:
            logger.exception(
                "Ошибка остановки TTS при завершении звонка."
            )

        # После этого прекращаем прослушивание и распознавание.
        try:
            self.call_session_service.stop()

        except Exception:
            logger.exception(
                "Ошибка остановки аудиосессии."
            )

        self._transcript_queue.put(self._STOP)

        # Дожидаемся завершения текущего запроса.
        if (
            worker is not None
            and worker is not current_thread
            and worker.ident is not None
        ):
            worker.join()

        with self._lock:
            self._active = False
            self._starting = False
            self._stopping = False
            self._chat_id = None

        self._shutdown_done.set()

        logger.info("Голосовой диалог завершён.")

        return True