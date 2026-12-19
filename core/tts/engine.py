import logging
import threading
import queue

import sounddevice as sd

from .base import TTSBase, TTSAudio


logger = logging.getLogger("voice_assistant.tts")


class TTSEngine:

    def __init__(self, synthesizer: TTSBase | None = None):
        self.synthesizer = synthesizer
        self.model_loaded = False

        self.stop_event = threading.Event()

        self.stream_queue = None
        self.stream_thread = None
        self.stream_error = None

    @property
    def enabled(self) -> bool:
        """Показывает, подключён ли синтезатор."""
        return self.synthesizer is not None

    @property
    def max_input_chars(self) -> int | None:
        """Возвращает ограничение длины входного текста провайдера."""

        if self.synthesizer is None:
            return None

        return self.synthesizer.max_input_chars

    def load_model(self) -> bool:
        """Загрузка выбранного синтезатора речи."""

        self.model_loaded = False

        if self.synthesizer is None:
            logger.info("TTS отключён")
            return False

        try:
            self.synthesizer.load_model()
            self.model_loaded = True

            logger.info("Модель TTS успешно загружена")
            return True

        except Exception:
            logger.exception("Ошибка загрузки модели TTS")
            raise

    def unload_model(self):
        """Освобождение ресурсов синтезатора."""

        if not self.model_loaded or self.synthesizer is None:
            return

        if self.stream_thread is not None:
            raise RuntimeError(
            "Нельзя выгрузить TTS во время потоковой озвучки."
            )

        logger.info("Начинается выгрузка TTS")

        self.synthesizer.unload_model()
        self.model_loaded = False

        logger.info("TTS успешно выгружена")

    def synthesize(self, text: str) -> TTSAudio:
        """Синтез текста в аудио."""

        if not self.model_loaded or self.synthesizer is None:
            raise RuntimeError("TTS недоступен: модель не загружена.")

        result = self.synthesizer.synthesize(text)

        if not isinstance(result, TTSAudio):
            raise TypeError(
                "Синтезатор должен возвращать объект TTSAudio."
            )

        return result


    def play_audio(self, result: TTSAudio):
        """Воспроизведение готового аудио."""

        if not isinstance(result, TTSAudio):
            raise TypeError(
                "Для воспроизведения необходимо передать объект TTSAudio."
            )

        if self.stop_event.is_set():
            return

        try:
            sd.play(
                result.audio,
                samplerate=result.sample_rate,
            )

            sd.wait()

        except Exception:
            logger.exception("Ошибка воспроизведения аудио TTS")
            raise

    def speak(self, text):
        """Синтез и воспроизведение речи."""

        if not self.model_loaded:
            return

        self.stop_event.clear()

        result = self.synthesize(text)

        if self.stop_event.is_set():
            return

        self.play_audio(result)

    def start_stream(self):
        """Запуск потоковой озвучки."""

        if not self.model_loaded:
            raise RuntimeError("TTS недоступен: модель не загружена.")

        if self.stream_thread is not None:
            raise RuntimeError("Потоковая озвучка уже запущена.")

        self.stop_event.clear()
        self.stream_error = None
        self.stream_queue = queue.Queue()

        self.stream_thread = threading.Thread(
            target=self._process_stream,
            daemon=True
        )

        self.stream_thread.start()
        logger.info("Запущен поток потоковой озвучки")

    def add_text(self, text):
        """Добавление фрагмента текста в очередь."""

        if self.stream_queue is None:
            raise RuntimeError("Потоковая озвучка не запущена.")

        if text and text.strip():
            self.stream_queue.put(text)

    def finish_stream(self):
        """Завершение очереди и ожидание озвучивания."""

        if self.stream_thread is None:
            return

        self.stream_queue.put(None)
        self.stream_thread.join()

        logger.info("Потоковая озвучка завершена")

        self.stream_thread = None
        self.stream_queue = None

        if self.stream_error is not None:
            error = self.stream_error
            self.stream_error = None
            raise error

    def _process_stream(self):
        """Последовательный синтез и воспроизведение фрагментов."""

        try:
            while True:

                text = self.stream_queue.get()

                if text is None:
                    break

                if self.stop_event.is_set():
                    continue

                result = self.synthesize(text)

                if self.stop_event.is_set():
                    continue

                self.play_audio(result)

        except Exception as exc:
            self.stream_error = exc
            logger.exception("Ошибка потоковой озвучки")

    def stop(self):
        """Остановка воспроизведения."""

        self.stop_event.set()
        sd.stop()
