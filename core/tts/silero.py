import gc
import logging

import numpy as np
import torch

from .base import TTSBase


logger = logging.getLogger("voice_assistant.tts.silero")


DEFAULT_REPO = "snakers4/silero-models"
DEFAULT_MODEL = "silero_tts"
DEFAULT_MODEL_VERSION = "v4_ru"
DEFAULT_LANGUAGE = "ru"
DEFAULT_SPEAKER = "xenia"
DEFAULT_SAMPLE_RATE = 48000
DEFAULT_DEVICE = "cpu"


class SileroTTS(TTSBase):

    def __init__(
        self,
        repo_or_dir: str = DEFAULT_REPO,
        model: str = DEFAULT_MODEL,
        model_version: str = DEFAULT_MODEL_VERSION,
        language: str = DEFAULT_LANGUAGE,
        speaker: str = DEFAULT_SPEAKER,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        device: str = DEFAULT_DEVICE,
    ):
        if sample_rate != DEFAULT_SAMPLE_RATE:
            raise ValueError(
                "На данный момент TTSEngine поддерживает "
                "частоту воспроизведения только 48000 Гц."
            )

        self.repo_or_dir = repo_or_dir
        self.model_name = model
        self.model_version = model_version
        self.language = language
        self.speaker = speaker
        self.sample_rate = sample_rate
        self.device = device

        self.model = None

    def load_model(self):
        """Загрузка выбранной модели Silero TTS."""

        logger.info(
            "Начинается загрузка Silero TTS: %s, версия %s",
            self.model_name,
            self.model_version,
        )

        try:
            self.model, _ = torch.hub.load(
                repo_or_dir=self.repo_or_dir,
                model=self.model_name,
                language=self.language,
                speaker=self.model_version,
            )

            self.model.to(torch.device(self.device))

        except Exception:
            logger.exception("Ошибка загрузки модели Silero TTS")
            raise

        logger.info("Модель Silero TTS успешно загружена")

    def unload_model(self):
        """Освобождение ресурсов Silero TTS."""

        if self.model is None:
            return

        logger.info("Выгружается Silero TTS")

        self.model = None
        gc.collect()

        logger.info("Silero TTS выгружена")

    def synthesize(self, text: str) -> np.ndarray:
        """Преобразование текста в аудио."""

        if self.model is None:
            raise RuntimeError("Silero TTS ещё не загружена.")

        audio = self.model.apply_tts(
            text=text,
            speaker=self.speaker,
            sample_rate=self.sample_rate,
        )

        return audio.cpu().numpy()
