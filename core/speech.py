
import os
import sysconfig
import threading
from pathlib import Path
import time
import numpy as np
import sounddevice as sd
import torch

from faster_whisper import WhisperModel
from silero_vad import load_silero_vad


# --------------------------------------------------
# Настройки
# --------------------------------------------------

SPEECH_RMS_THRESHOLD = 0.01
MICROPHONE_DEVICE = 1
SAMPLE_RATE = 16000
MIN_RECORDING_LENGTH = SAMPLE_RATE // 2
VAD_SPEECH_THRESHOLD = 0.5
VAD_CHUNK_SIZE = 512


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

        self.vad = None
        self.vad_audio_buffer = np.empty(0, dtype=np.float32)

        self.last_voice_time = None
        self.speech_detected = False
        self.chunks = []
        self.monitoring_interruption = False
        self.interruption_detected = False
        self.interruption_buffer = []
        self.stream = None
        self.lock = threading.Lock()

        

    def load_model(self):
        """Загрузка Whisper и Silero VAD."""

        print("Загружаю Whisper Small на GTX 1070 Ti...")

        self.whisper = WhisperModel(
            "small",
            device="cuda",
            compute_type="int8",
            local_files_only=True
        )

        print("Whisper загружен.")

        print("Загружаю Silero VAD на CPU...")

        self.vad = load_silero_vad()
        self.vad.reset_states()

        print("Silero VAD загружен.")

    def start_recording(self):
        """Начало записи с микрофона."""

        if self.stream is not None:
            raise RuntimeError("Запись уже выполняется.")

        with self.lock:
            self.chunks = []
            self.last_voice_time = None
            self.speech_detected = False
            self.monitoring_interruption = False
            self.interruption_detected = False

        def callback(indata, frames, time_info, status):

            if status:
                print("Статус аудио:", status)

            # Измеряем громкость, не изменяя исходный звук
            rms = float(np.sqrt(np.mean(np.square(indata))))
            current_time = time.monotonic()

            with self.lock:
                self.chunks.append(indata.copy())

            if rms >= SPEECH_RMS_THRESHOLD:
                self.last_voice_time = current_time
                self.speech_detected = True

        self.stream = sd.InputStream(
            device=MICROPHONE_DEVICE,
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            callback=callback
        )

        self.stream.start()

    def start_interruption_monitor(self):
        """Ожидание речи пользователя во время озвучивания."""

        if self.stream is not None:
            raise RuntimeError("Аудиопоток уже запущен.")

        if self.vad is None:
            raise RuntimeError("Silero VAD ещё не загружен.")

        self.vad.reset_states()
        self.vad_audio_buffer = np.empty(0, dtype=np.float32)

        with self.lock:
            self.chunks = []
            self.interruption_buffer = []
            self.last_voice_time = None
            self.speech_detected = False
            self.monitoring_interruption = True
            self.interruption_detected = False

        def callback(indata, frames, time_info, status):

            if status:
                print("Статус аудио:", status)

            current_time = time.monotonic()

            # Получаем аудио без изменения исходного сигнала.
            audio = indata[:, 0].copy()

            # Накапливаем данные для блоков VAD по 512 отсчётов.
            self.vad_audio_buffer = np.concatenate(
                (self.vad_audio_buffer, audio)
            )

            vad_speech_detected = False

            while len(self.vad_audio_buffer) >= VAD_CHUNK_SIZE:

                vad_chunk = self.vad_audio_buffer[:VAD_CHUNK_SIZE]

                self.vad_audio_buffer = (
                    self.vad_audio_buffer[VAD_CHUNK_SIZE:]
                )

                tensor = torch.from_numpy(vad_chunk.copy())

                with torch.inference_mode():
                    probability = float(
                        self.vad(tensor, SAMPLE_RATE).item()
                    )

                if probability >= VAD_SPEECH_THRESHOLD:
                    vad_speech_detected = True

            with self.lock:

                if not self.monitoring_interruption:
                    return

                if not self.interruption_detected:

                    # Сохраняем последние 300 мс аудио.
                    self.interruption_buffer.append(audio.reshape(-1, 1))

                    max_buffer_chunks = max(
                        1,
                        int(0.3 * SAMPLE_RATE / frames)
                    )

                    self.interruption_buffer = (
                        self.interruption_buffer[-max_buffer_chunks:]
                    )

                    if vad_speech_detected:

                        self.interruption_detected = True
                        self.speech_detected = True
                        self.last_voice_time = current_time

                        # Передаём Whisper начало фразы.
                        self.chunks.extend(self.interruption_buffer)
                        self.interruption_buffer.clear()

                else:

                    # После обнаружения речи продолжаем запись.
                    self.chunks.append(audio.reshape(-1, 1))

                    if vad_speech_detected:
                        self.last_voice_time = current_time

        self.stream = sd.InputStream(
            device=MICROPHONE_DEVICE,
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            callback=callback
        )

        try:
            self.stream.start()

        except Exception:

            self.stream = None

            with self.lock:
                self.monitoring_interruption = False

            raise

    def has_interruption(self):
        """Проверяет, обнаружен ли голос пользователя."""

        with self.lock:
            return self.interruption_detected
        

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

            self.monitoring_interruption = False
            self.interruption_detected = False
            self.interruption_buffer.clear()

            self.last_voice_time = None
            self.speech_detected = False

        if not chunks:
            return None

        audio = np.concatenate(
            chunks,
            axis=0
        ).flatten()

        if len(audio) < MIN_RECORDING_LENGTH:
            print(
                f"Запись слишком короткая: "
                f"{len(audio) / SAMPLE_RATE:.2f} сек."
            )
            return None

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
            self.interruption_buffer.clear()

            self.monitoring_interruption = False
            self.interruption_detected = False

            self.last_voice_time = None
            self.speech_detected = False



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



    def get_silence_duration(self):
        """Возвращает длительность текущей тишины."""

        with self.lock:

            if not self.speech_detected:
                return None

            return time.monotonic() - self.last_voice_time