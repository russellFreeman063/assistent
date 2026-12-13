
import os
import sysconfig
from pathlib import Path
import logging

from faster_whisper import WhisperModel
from core.speech.recognizer.base import RecognizerBase


logger = logging.getLogger("voice_assistant.speech.recognizer")


# --------------------------------------------------
# CUDA-библиотеки для Whisper
# --------------------------------------------------

site_packages = Path(sysconfig.get_paths()["purelib"])
nvidia_dir = site_packages / "nvidia"

dll_dirs = [
    str(directory)
    for directory in nvidia_dir.glob("*/bin")
]

os.environ["PATH"] = (
    os.pathsep.join(dll_dirs)
    + os.pathsep
    + os.environ["PATH"]
)

dll_handles = [
    os.add_dll_directory(directory)
    for directory in dll_dirs
]


# --------------------------------------------------
# Распознавание речи через Faster Whisper
# --------------------------------------------------

class FasterWhisperRecognizer(RecognizerBase):

    def __init__(self):
        self.model = None

    def load_model(self):
        """Загрузка модели Whisper Small."""

        logger.info("Начинается загрузка Whisper Small")

        try:
            self.model = WhisperModel(
                "small",
                device="cuda",
                compute_type="int8",
                local_files_only=True
            )

        except Exception:
            logger.exception("Ошибка загрузки Whisper Small")
            raise

        print("Whisper загружен.")
        logger.info("Whisper Small успешно загружен")

    def recognize(self, audio):
        """Распознавание аудио через Whisper."""

        if self.model is None:
            raise RuntimeError("Whisper ещё не загружен.")

        logger.info("Начато распознавание речи через Whisper")

        try:
            segments, info = self.model.transcribe(
                audio,
                language="ru",
                beam_size=5
            )

            text = " ".join(
                segment.text.strip()
                for segment in segments
            )

            logger.info("Распознавание речи успешно завершено")

            return text.strip()

        except Exception:
            logger.exception("Ошибка распознавания речи Whisper")
            raise
