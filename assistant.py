
import os
import sysconfig
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import sounddevice as sd

# --------------------------------------------------
# Настройки
# --------------------------------------------------

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = "qwen32k:latest"

MICROPHONE_DEVICE = 1
SAMPLE_RATE = 16000
TTS_SAMPLE_RATE = 48000

# --------------------------------------------------
# Подключение CUDA-библиотек для Whisper
# --------------------------------------------------

site_packages = Path(sysconfig.get_paths()["purelib"])
nvidia_dir = site_packages / "nvidia"

dll_dirs = [str(x) for x in nvidia_dir.glob("*/bin")]

os.environ["PATH"] = (
    os.pathsep.join(dll_dirs) + os.pathsep + os.environ["PATH"]
)

dll_handles = [
    os.add_dll_directory(directory)
    for directory in dll_dirs
]

# --------------------------------------------------
# Загрузка Whisper
# --------------------------------------------------

from faster_whisper import WhisperModel

print("\nЗагружаю Whisper Small на GTX 1070 Ti...")

whisper = WhisperModel(
    "small",
    device="cuda",
    compute_type="int8",
    local_files_only=True
)

print("Whisper загружен.")

# --------------------------------------------------
# Загрузка Silero TTS
# --------------------------------------------------

import torch

print("\nЗагружаю русский голос Xenia...")

tts, _ = torch.hub.load(
    repo_or_dir="snakers4/silero-models",
    model="silero_tts",
    language="ru",
    speaker="v4_ru"
)

tts.to(torch.device("cpu"))

print("Голос Xenia загружен.")

# --------------------------------------------------
# История разговора
# --------------------------------------------------

messages = [
    {
        "role": "system",
        "content": (
            "Ты локальный голосовой помощник. "
            "Общайся на русском языке. "
            "Отвечай естественно, понятно и по существу. "
            "Не используй Markdown, таблицы и списки, "
            "если они не нужны для понимания. "
            "Твои ответы будут произноситься голосом."
        )
    }
]

# --------------------------------------------------
# Запись с микрофона
# --------------------------------------------------

def record_audio():
    chunks = []

    def callback(indata, frames, time_info, status):
        if status:
            print("Статус аудио:", status)

        chunks.append(indata.copy())

    input("\nНажми Enter, чтобы начать говорить...")

    print("Слушаю. Говори...")
    
    with sd.InputStream(
        device=MICROPHONE_DEVICE,
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        callback=callback
    ):
        input("Нажми Enter, чтобы закончить запись...\n")

    if not chunks:
        print("Запись пустая.")
        return None

    audio = np.concatenate(chunks, axis=0).flatten()

    if len(audio) < SAMPLE_RATE // 2:
        print("Слишком короткая запись.")
        return None

    return audio

# --------------------------------------------------
# Распознавание речи
# --------------------------------------------------

def recognize_speech(audio):
    print("\nРаспознаю речь...")

    segments, info = whisper.transcribe(
        audio,
        language="ru",
        beam_size=5
    )

    text = " ".join(segment.text.strip() for segment in segments)

    return text.strip()

# --------------------------------------------------
# Запрос к Ollama
# --------------------------------------------------

def ask_ollama(user_text):
    messages.append({
        "role": "user",
        "content": user_text
    })

    payload = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "think": False,
        "stream": False
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    answer = result["message"]["content"].strip()

    messages.append({
        "role": "assistant",
        "content": answer
    })

    return answer

# --------------------------------------------------
# Озвучивание ответа
# --------------------------------------------------

def speak(text):
    print("\nОзвучиваю ответ...")

    audio = tts.apply_tts(
        text=text,
        speaker="xenia",
        sample_rate=TTS_SAMPLE_RATE
    )

    sd.play(audio.cpu().numpy(), samplerate=TTS_SAMPLE_RATE)
    sd.wait()

# --------------------------------------------------
# Основной цикл
# --------------------------------------------------

print("\n" + "=" * 50)
print("ЛОКАЛЬНЫЙ ГОЛОСОВОЙ ПОМОЩНИК")
print("=" * 50)

print("Модель:", OLLAMA_MODEL)
print("Распознавание: Whisper Small / GPU")
print("Голос: Silero Xenia / CPU")
print("\nДля выхода нажми Ctrl+C.")

try:
    while True:
        audio = record_audio()

        if audio is None:
            continue

        user_text = recognize_speech(audio)

        if not user_text:
            print("Речь не распознана.")
            continue

        print("\nТы:", user_text)

        try:
            print("\nДумаю...")
            answer = ask_ollama(user_text)

            print("\nПомощник:", answer)

            if answer:
                speak(answer)

        except Exception as error:
            print("\nОшибка обращения к Ollama:", error)

except KeyboardInterrupt:
    print("\n\nПомощник остановлен.")
