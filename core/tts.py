
import threading

import sounddevice as sd
import torch


TTS_SAMPLE_RATE = 48000


class TTSEngine:

    def __init__(self):
        self.model = None
        self.stop_event = threading.Event()

    def load_model(self):
        """Загрузка русской модели Silero."""

        print("Загружаю Silero TTS...")

        self.model, _ = torch.hub.load(
            repo_or_dir="snakers4/silero-models",
            model="silero_tts",
            language="ru",
            speaker="v4_ru"
        )

        self.model.to(torch.device("cpu"))

        print("Silero TTS загружена.")

    def speak(self, text):
        """Синтез и воспроизведение речи."""

        if self.model is None:
            raise RuntimeError("TTS ещё не загружена.")

        self.stop_event.clear()

        audio = self.model.apply_tts(
            text=text,
            speaker="xenia",
            sample_rate=TTS_SAMPLE_RATE
        )

        if self.stop_event.is_set():
            return

        sd.play(
            audio.cpu().numpy(),
            samplerate=TTS_SAMPLE_RATE
        )

        sd.wait()

    def stop(self):
        """Остановка воспроизведения."""

        self.stop_event.set()
        sd.stop()
