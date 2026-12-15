import logging
import gc

import numpy as np
import torch
from silero_vad import load_silero_vad

from .base import VADBase


logger = logging.getLogger("voice_assistant.speech.vad")


DEFAULT_SAMPLE_RATE = 16000
DEFAULT_THRESHOLD = 0.5


class SileroVAD(VADBase):

    def __init__(
        self,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        threshold: float = DEFAULT_THRESHOLD,
    ):
        if sample_rate != DEFAULT_SAMPLE_RATE:
            raise ValueError(
                "На данный момент SpeechEngine поддерживает "
                "частоту дискретизации VAD только 16000 Гц."
            )

        if not 0.0 <= threshold <= 1.0:
            raise ValueError(
                "Порог VAD должен находиться в диапазоне от 0 до 1."
            )

        self.sample_rate = sample_rate
        self.threshold = threshold
        self.model = None

    def load_model(self):
        """Загрузка модели Silero VAD."""

        logger.info("Начинается загрузка Silero VAD")

        try:
            self.model = load_silero_vad()
            self.reset_states()

        except Exception:
            logger.exception("Ошибка загрузки Silero VAD")
            raise

        logger.info("Silero VAD успешно загружен")

    def unload_model(self):
        """Освобождение ресурсов Silero VAD."""

        if self.model is None:
            return

        logger.info("Выгружается Silero VAD")

        self.model = None
        gc.collect()

        logger.info("Silero VAD выгружен")

    def reset_states(self):
        """Сброс внутреннего состояния модели."""

        if self.model is None:
            raise RuntimeError("Silero VAD ещё не загружен.")

        self.model.reset_states()

    def predict(self, audio_chunk: np.ndarray) -> float:
        """Возвращает вероятность наличия речи."""

        if self.model is None:
            raise RuntimeError("Silero VAD ещё не загружен.")

        tensor = torch.from_numpy(
            np.asarray(audio_chunk, dtype=np.float32).copy()
        )

        with torch.inference_mode():
            probability = self.model(
                tensor,
                self.sample_rate
            )

        return float(probability.item())

    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """Проверяет наличие речи."""

        return self.predict(audio_chunk) >= self.threshold
