import logging
from threading import Lock

from application.services.tts_stream_session import TTSStreamSession


logger = logging.getLogger("voice_assistant.tts_service")


class TTSService:
    """Прикладной сервис синтеза и воспроизведения речи."""

    def __init__(self, engine_manager):
        self.engine_manager = engine_manager

        self._lock = Lock()
        self._active_session = None

    @property
    def enabled(self) -> bool:
        """Показывает, включён ли TTS в конфигурации приложения."""

        return self.engine_manager.get_status("tts")["enabled"]

    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return self._active_session is not None

    def start_stream(self) -> TTSStreamSession:
        """Создаёт и запускает новую потоковую сессию озвучивания."""

        session = TTSStreamSession(
            engine_manager=self.engine_manager,
            on_close=self._on_session_closed,
        )

        with self._lock:
            if self._active_session is not None:
                raise RuntimeError(
                    "Сейчас уже выполняется озвучивание."
                )

            # Регистрируем сессию до загрузки движка.
            # Это позволяет другому потоку запросить её остановку.
            self._active_session = session

        try:
            session._start()

        except BaseException:
            with self._lock:
                if self._active_session is session:
                    self._active_session = None

            raise

        return session

    def _on_session_closed(self, session):
        """Удаляет завершённую сессию из активного состояния."""

        with self._lock:
            if self._active_session is session:
                self._active_session = None

    def speak(self, text: str):
        """Озвучивает готовый текст через потоковую сессию."""

        if not isinstance(text, str):
            raise TypeError(
                "Текст для озвучивания должен быть строкой."
            )

        if not text.strip():
            raise ValueError(
                "Нельзя озвучить пустое сообщение."
            )

        session = self.start_stream()

        try:
            session.feed(text)

        except BaseException:
            session.stop()
            raise

        session.finish()

    def stop(self) -> bool:
        """Останавливает текущую сессию озвучивания."""

        with self._lock:
            session = self._active_session

        if session is None:
            return False

        return session.stop()