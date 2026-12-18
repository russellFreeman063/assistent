import logging
from threading import Lock


logger = logging.getLogger("voice_assistant.tts_service")


class TTSService:
    """Прикладной сервис синтеза и воспроизведения речи."""

    def __init__(self, engine_manager):
        self.engine_manager = engine_manager

        self._lock = Lock()
        self._active_engine = None
        self._speaking = False

    @property
    def enabled(self) -> bool:
        """Показывает, включён ли TTS в конфигурации приложения."""

        return self.engine_manager.get_status("tts")["enabled"]
    
    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return self._speaking

    def speak(self, text: str):
        """Озвучивает текст через управляемый TTS-движок."""

        if not isinstance(text, str):
            raise TypeError("Текст для озвучивания должен быть строкой.")

        if not text.strip():
            raise ValueError("Нельзя озвучить пустое сообщение.")

        with self._lock:
            if self._speaking:
                raise RuntimeError(
                    "Сейчас уже выполняется озвучивание."
                )

            self._speaking = True

        try:
            with self.engine_manager.acquire("tts") as engine:

                with self._lock:
                    self._active_engine = engine

                try:
                    engine.speak(text)

                finally:
                    with self._lock:
                        self._active_engine = None

        finally:
            with self._lock:
                self._speaking = False

    def stop(self) -> bool:
        """Останавливает текущее воспроизведение, если оно запущено."""

        with self._lock:
            engine = self._active_engine

        if engine is None:
            return False

        engine.stop()
        return True