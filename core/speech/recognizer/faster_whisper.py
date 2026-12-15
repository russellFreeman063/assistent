import os
import sysconfig
from pathlib import Path
import logging
import gc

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

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cuda",
        compute_type: str = "int8",
        local_files_only: bool = True,
        language: str = "ru",
        beam_size: int = 5,
    ):
        self.model = None

        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.local_files_only = local_files_only
        self.language = language
        self.beam_size = beam_size

    def load_model(self):
        """Загрузка выбранной модели Faster Whisper."""

        logger.info(
            "Начинается загрузка Faster Whisper: %s",
            self.model_size,
        )

        try:
            self.model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                local_files_only=self.local_files_only,
            )

        except Exception as exc:
            logger.exception(
                "Ошибка загрузки Faster Whisper: %s",
                self.model_size,
            )

            raise RuntimeError(
                f"Не удалось загрузить модель Whisper «{self.model_size}» "
                f"(устройство: {self.device}, "
                f"compute_type: {self.compute_type}). "
                "Убедитесь, что модель доступна локально "
                "и выбранные настройки устройства поддерживаются."
            ) from exc

        print("Whisper загружен.")

        logger.info(
            "Faster Whisper успешно загружен: %s",
            self.model_size,
        )

    def unload_model(self):
        """Освобождение ресурсов Faster Whisper."""

        if self.model is None:
            return

        logger.info("Выгружается Faster Whisper")

        self.model = None
        gc.collect()

        logger.info("Faster Whisper выгружен")

    def recognize(self, audio):
        """Распознавание аудио через Faster Whisper."""

        if self.model is None:
            raise RuntimeError("Whisper ещё не загружен.")

        logger.info("Начато распознавание речи через Whisper")

        try:
            segments, info = self.model.transcribe(
                audio,
                language=self.language,
                beam_size=self.beam_size,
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
