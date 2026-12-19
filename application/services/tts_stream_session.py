import logging
import threading

from core.tts.text_buffer import SentenceTextBuffer


logger = logging.getLogger("voice_assistant.tts_stream_session")


class TTSStreamSession:
    """Управляет одной потоковой сессией синтеза и воспроизведения речи."""

    def __init__(self, *, engine_manager, on_close=None):
        self.engine_manager = engine_manager
        self.on_close = on_close

        self._lock = threading.RLock()
        self._finish_lock = threading.Lock()

        self._started_event = threading.Event()

        self._engine = None
        self._lease = None
        self._buffer = None

        self._started = False
        self._closing = False
        self._finished = False
        self._stop_requested = False
        self._close_notified = False

        self._finish_error = None

    @property
    def is_active(self):
        with self._lock:
            return self._started and not self._finished

    def _start(self):
        """Получает движок и запускает его потоковую очередь."""

        lease = self.engine_manager.acquire("tts")

        engine = None
        lease_entered = False
        stream_started = False

        try:
            engine = lease.__enter__()
            lease_entered = True

            engine.start_stream()
            stream_started = True

            buffer = SentenceTextBuffer(
                max_chars=engine.max_input_chars,
            )

        except BaseException as exc:
            # Если очередь уже запустилась, обязательно закрываем её.
            if stream_started:
                try:
                    engine.stop()
                    engine.finish_stream()

                except Exception:
                    logger.exception(
                        "Ошибка очистки TTS после неудачного запуска."
                    )

            if lease_entered:
                try:
                    lease.__exit__(
                        type(exc),
                        exc,
                        exc.__traceback__,
                    )

                except Exception:
                    logger.exception(
                        "Ошибка освобождения TTS lease после запуска."
                    )

            with self._lock:
                self._finished = True
                self._finish_error = exc

            self._started_event.set()
            self._notify_closed()

            raise

        with self._lock:
            self._engine = engine
            self._lease = lease
            self._buffer = buffer
            self._started = True

        self._started_event.set()

        logger.info("Потоковая TTS-сессия запущена.")

    def feed(self, text: str) -> bool:
        """Передаёт очередную часть текста в буфер предложений."""

        if not isinstance(text, str):
            raise TypeError(
                "Фрагмент текста для TTS должен быть строкой."
            )

        with self._lock:
            if self._stop_requested:
                return False

            if not self._started or self._finished or self._closing:
                raise RuntimeError(
                    "Потоковая TTS-сессия не принимает текст."
                )

            chunks = self._buffer.feed(text)

            for chunk in chunks:
                self._engine.add_text(chunk)

            return True

    def finish(self) -> bool:
        """Передаёт остаток буфера и дожидается окончания озвучивания."""

        self._started_event.wait()

        with self._finish_lock:

            with self._lock:
                if self._finished:
                    if self._finish_error is not None:
                        raise self._finish_error

                    return False

                if not self._started:
                    return False

                self._closing = True

                engine = self._engine
                lease = self._lease

                error = None

                # При отмене не отправляем последний накопленный текст.
                if not self._stop_requested:
                    try:
                        for chunk in self._buffer.finish():
                            engine.add_text(chunk)

                    except BaseException as exc:
                        error = exc
                        self._stop_requested = True

            if error is not None:
                try:
                    engine.stop()

                except Exception:
                    logger.exception(
                        "Ошибка остановки TTS после ошибки добавления текста."
                    )

            # finish_stream закрывает очередь и ожидает её worker.
            try:
                engine.finish_stream()

            except BaseException as exc:
                if error is None:
                    error = exc

                else:
                    logger.exception(
                        "Дополнительная ошибка при завершении TTS."
                    )

            # Lease освобождается только после завершения worker.
            try:
                lease.__exit__(None, None, None)

            except BaseException as exc:
                if error is None:
                    error = exc

                else:
                    logger.exception(
                        "Дополнительная ошибка освобождения TTS lease."
                    )

            finally:
                with self._lock:
                    self._engine = None
                    self._lease = None
                    self._buffer = None

                    self._finished = True
                    self._finish_error = error

                self._notify_closed()

            logger.info("Потоковая TTS-сессия завершена.")

            if error is not None:
                raise error

            return True

    def stop(self) -> bool:
        """Немедленно прерывает озвучивание и закрывает потоковую сессию."""

        with self._lock:
            if self._finished:
                return False

            self._stop_requested = True

        # Если движок ещё загружается, ждём окончания его инициализации.
        self._started_event.wait()

        with self._lock:
            if self._finished:
                return False

            engine = self._engine

        if engine is None:
            return False

        # Останавливаем синтез/воспроизведение до закрытия очереди.
        try:
            engine.stop()

        except Exception:
            logger.exception(
                "Ошибка немедленной остановки TTS."
            )

        try:
            self.finish()

        except Exception:
            # Подробная ошибка остаётся доступной через finish().
            # Здесь главное — завершить освобождение ресурсов.
            logger.exception(
                "Ошибка завершения остановленной TTS-сессии."
            )

        return True

    def _notify_closed(self):
        """Уведомляет TTSService о полном закрытии сессии."""

        with self._lock:
            if self._close_notified:
                return

            self._close_notified = True
            callback = self.on_close

        if callback is not None:
            try:
                callback(self)

            except Exception:
                logger.exception(
                    "Ошибка callback завершения TTS-сессии."
                )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is None:
            self.finish()

        else:
            self.stop()

        return False