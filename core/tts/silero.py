
import logging

import numpy as np
import torch

from .base import TTSBase


logger = logging.getLogger("voice_assistant.tts.silero")

TTS_SAMPLE_RATE = 48000


class SileroTTS(TTSBase):

    def __init__(self):
        self.model = None

    def load_model(self):
        """Загрузка русской модели Silero TTS."""

        logger.info("Начинается загрузка модели Silero TTS")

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

        logger.info("Модель Silero TTS успешно загружена")

    def synthesize(self, text: str) -> np.ndarray:
        """Преобразование текста в аудио."""

        if self.model is None:
            raise RuntimeError("Silero TTS ещё не загружена.")

        audio = self.model.apply_tts(
            text=text,
            speaker="xenia",
            sample_rate=TTS_SAMPLE_RATE
        )

        return audio.cpu().numpy()
