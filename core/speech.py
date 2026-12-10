
import os
import sysconfig
import threading
from pathlib import Path

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel


# --------------------------------------------------
# Настройки
# --------------------------------------------------

MICROPHONE_DEVICE = 1
SAMPLE_RATE = 16000
MIN_RECORDING_LENGTH = SAMPLE_RATE // 2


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
# Голосовой движок
# --------------------------------------------------

class SpeechEngine:

    def __init__(self):
        self.whisper = None

        self.chunks = []
        self.stream = None
        self.lock = threading.Lock()

    def load_model(self):
        """Загрузка Whisper на GPU."""

        print("Загружаю Whisper Small на GTX 1070 Ti...")

        self.whisper = WhisperModel(
            "small",
            device="cuda",
            compute_type="int8",
            local_files_only=True
        )

        print("Whisper загружен.")

    def start_recording(self):
        """Начало записи с микрофона."""

        if self.stream is not None:
            raise RuntimeError("Запись уже выполняется.")

        with self.lock:
            self.chunks = []

        def callback(indata, frames, time_info, status):
            if status:
                print("Статус аудио:", status)

            with self.lock:
                self.chunks.append(indata.copy())

        self.stream = sd.InputStream(
            device=MICROPHONE_DEVICE,
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            callback=callback
        )

        self.stream.start()

    def stop_recording(self):
        """Остановка записи и получение аудио."""

        if self.stream is None:
            return None

        stream = self.stream
        self.stream = None

        stream.stop()
        stream.close()

        with self.lock:
            chunks = self.chunks.copy()
            self.chunks.clear()

        if not chunks:
            return None

        audio = np.concatenate(
            chunks,
            axis=0
        ).flatten()

        if len(audio) < MIN_RECORDING_LENGTH:
            return None

    # Проверка громкости записи
        

        return audio
        

    def cancel_recording(self):
        """Отмена записи без сохранения аудио."""

        if self.stream is not None:
            stream = self.stream
            self.stream = None

            stream.stop()
            stream.close()

        with self.lock:
            self.chunks.clear()

    def recognize_speech(self, audio):
        """Распознавание речи через Whisper."""

        if self.whisper is None:
            raise RuntimeError("Whisper ещё не загружен.")

        segments, info = self.whisper.transcribe(
            audio,
            language="ru",
            beam_size=5
        )

        text = " ".join(
            segment.text.strip()
            for segment in segments
        )

        return text.strip()
