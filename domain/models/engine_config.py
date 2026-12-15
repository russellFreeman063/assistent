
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
                "language": "ru",
                "speaker": "xenia",
                "sample_rate": 48000,
                "device": "cpu",
            },
        },
    },
}
