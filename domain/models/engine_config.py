
from typing import Any, TypedDict


class EngineSelectionConfig(TypedDict):
    enabled: bool
    provider: str
    providers: dict[str, dict[str, Any]]


class EnginesConfig(TypedDict):
    schema_version: int
    llm: EngineSelectionConfig
    asr: EngineSelectionConfig
    vad: EngineSelectionConfig
    tts: EngineSelectionConfig


DEFAULT_ENGINE_CONFIG: EnginesConfig = {
    "schema_version": 1,

    "llm": {
        "enabled": True,
        "provider": "ollama",
        "providers": {
            "ollama": {
                "url": "http://127.0.0.1:11434/api/chat",
                "model": "qwen32k:latest",
                "think": False,
                "timeout": 180,
            },

            "llama_cpp": {
                "model_path": "",
                "n_ctx": 4096,
                "n_batch": 512,
                "n_threads": 0,
                "n_gpu_layers": 0,
                "use_mmap": True,
                "chat_format": None,
                "temperature": 0.7,
                "top_p": 0.9,
                "repeat_penalty": 1.1,
                "max_tokens": 2048,
            },
        },
    },

    "asr": {
        "enabled": True,
        "provider": "faster_whisper",
        "providers": {
            "faster_whisper": {
                "model_size": "small",
                "device": "cuda",
                "compute_type": "int8",
                "local_files_only": True,
                "language": "ru",
                "beam_size": 5,
            },
        },
    },

    "vad": {
        "enabled": True,
        "provider": "silero",
        "providers": {
            "silero": {
                "sample_rate": 16000,
                "threshold": 0.5,
            },
        },
    },

    "tts": {
        "enabled": True,
        "provider": "silero",
        "providers": {
            "silero": {
                "repo_or_dir": "snakers4/silero-models",
                "model": "silero_tts",
                "model_version": "v4_ru",
                "language": "ru",
                "speaker": "xenia",
                "speech_rate": "medium",
                "sample_rate": 48000,
                "device": "cpu",
            },
        },
    },
}
