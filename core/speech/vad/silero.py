
import logging

import numpy as np
import torch
from silero_vad import load_silero_vad

from .base import VADBase


logger = logging.getLogger("voice_assistant.speech.vad")


SAMPLE_RATE = 16000
VAD_SPEECH_THRESHOLD = 0.5


class SileroVAD(VADBase):

    def __init__(self):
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
            probability = self.model(tensor, SAMPLE_RATE)

        return float(probability.item())

    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """Проверяет наличие речи."""

        return self.predict(audio_chunk) >= VAD_SPEECH_THRESHOLD
