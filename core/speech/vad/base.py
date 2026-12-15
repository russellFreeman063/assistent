
from abc import ABC, abstractmethod

import numpy as np


class VADBase(ABC):
    """Базовый интерфейс определения голосовой активности."""

    @abstractmethod
    def load_model(self):
        """Загрузка модели VAD."""
        pass

    @abstractmethod
    def reset_states(self):
        """Сброс внутреннего состояния модели."""
        pass

    @abstractmethod
    def predict(self, audio_chunk: np.ndarray) -> float:
        """Возвращает вероятность наличия речи."""
        pass

    @abstractmethod
    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """Определяет, содержит ли аудиоблок речь."""
        pass

    @abstractmethod
    def unload_model(self):
        """Освобождение ресурсов модели VAD."""
        pass
