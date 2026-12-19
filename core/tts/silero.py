import gc
import logging
from xml.sax.saxutils import escape

import numpy as np
import torch

from .base import TTSBase, TTSAudio
from .silero_settings import (
    DEFAULT_SPEECH_RATE,
    SUPPORTED_SPEECH_RATES,
)


logger = logging.getLogger("voice_assistant.tts.silero")


DEFAULT_REPO = "snakers4/silero-models"
DEFAULT_MODEL = "silero_tts"
DEFAULT_MODEL_VERSION = "v4_ru"
DEFAULT_LANGUAGE = "ru"
DEFAULT_SPEAKER = "xenia"
DEFAULT_SAMPLE_RATE = 48000
DEFAULT_DEVICE = "cpu"
MAX_INPUT_CHARS = 768


class SileroTTS(TTSBase):

    def __init__(
        self,
        repo_or_dir: str = DEFAULT_REPO,
        model: str = DEFAULT_MODEL,
        model_version: str = DEFAULT_MODEL_VERSION,
        language: str = DEFAULT_LANGUAGE,
        speaker: str = DEFAULT_SPEAKER,
        speech_rate: str = DEFAULT_SPEECH_RATE,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        device: str = DEFAULT_DEVICE,
    ):

        self.repo_or_dir = repo_or_dir
        self.model_name = model
        self.model_version = model_version
        self.language = language
        self.speaker = speaker

        if (
            not isinstance(speech_rate, str)
            or speech_rate not in SUPPORTED_SPEECH_RATES
        ):
            raise ValueError(
                f"Неподдерживаемый темп речи: {speech_rate}"
            )

        self.speech_rate = speech_rate
        self.sample_rate = sample_rate
        self.device = device

        self.model = None

    @property
    def max_input_chars(self) -> int:
        return MAX_INPUT_CHARS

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

    def synthesize(self, text: str) -> TTSAudio:
        """Преобразование текста в аудио с использованием SSML."""

        if self.model is None:
            raise RuntimeError("Silero TTS ещё не загружена.")

        if not isinstance(text, str):
            raise TypeError("Текст для синтеза должен быть строкой.")

        if not text.strip():
            raise ValueError("Нельзя синтезировать пустой текст.")

        # Экранируем текст, чтобы содержимое ответа LLM
        # не воспринималось моделью как управляющая SSML-разметка.
        escaped_text = escape(text)

        ssml_text = (
            "<speak>"
            f'<prosody rate="{self.speech_rate}">'
            f"{escaped_text}"
            "</prosody>"
            "</speak>"
        )

        audio = self.model.apply_tts(
            ssml_text=ssml_text,
            speaker=self.speaker,
            sample_rate=self.sample_rate,
        )

        return TTSAudio(
            audio=audio.cpu().numpy(),
            sample_rate=self.sample_rate,
        )
