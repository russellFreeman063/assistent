
import threading

import sounddevice as sd
import torch
import queue
import logging

logger = logging.getLogger("voice_assistant.tts")


TTS_SAMPLE_RATE = 48000


class TTSEngine:

    def __init__(self):
        self.model = None
        self.stop_event = threading.Event()

        self.stream_queue = None
        self.stream_thread = None
        self.stream_error = None

    def load_model(self):
        """Загрузка русской модели Silero."""

        logger.info("Начинается загрузка модели Silero TTS")
        print("Загружаю Silero TTS...")

        try:
            self.model, _ = torch.hub.load(
                repo_or_dir="snakers4/silero-models",
                model="silero_tts",
                language="ru",
                speaker="v4_ru"
            )

            self.model.to(torch.device("cpu"))

        except Exception:
            logger.exception("Ошибка загрузки модели Silero TTS")
            raise

        print("Silero TTS загружена.")
        logger.info("Модель Silero TTS успешно загружена")


    def synthesize(self, text):
        """Синтез текста в аудио без воспроизведения."""

        if self.model is None:
            raise RuntimeError("TTS ещё не загружена.")

        return self.model.apply_tts(
            text=text,
            speaker="xenia",
            sample_rate=TTS_SAMPLE_RATE
        )

    def play_audio(self, audio):
        """Воспроизведение готового аудио."""

        if self.stop_event.is_set():
            return

        try:
            sd.play(
                audio.cpu().numpy(),
                samplerate=TTS_SAMPLE_RATE
            )

            sd.wait()
        except Exception:
            logger.exception("Ошибка воспроизведения аудио TTS")
            raise

    def speak(self, text):
        """Синтез и воспроизведение речи."""

        self.stop_event.clear()

        audio = self.synthesize(text)

        if self.stop_event.is_set():
            return

        self.play_audio(audio)



    def start_stream(self):
        """Запуск потоковой озвучки."""

        if self.model is None:
            raise RuntimeError("TTS ещё не загружена.")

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

        logger.info("Поток потоковой озвучки завершён")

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

                audio = self.synthesize(text)

                if self.stop_event.is_set():
                    continue

                self.play_audio(audio)

        except Exception as exc:
            self.stream_error = exc



    def stop(self):
        """Остановка воспроизведения."""

        self.stop_event.set()
        sd.stop()
