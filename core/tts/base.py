
from abc import ABC, abstractmethod

import numpy as np


class TTSBase(ABC):
    """Базовый интерфейс синтезатора речи."""

    @abstractmethod
    def load_model(self):
        """Загрузка модели синтеза речи."""
        pass

    @abstractmethod
    def synthesize(self, text: str) -> np.ndarray:
        """Преобразование текста в аудиомассив."""
        pass

    @abstractmethod
    def unload_model(self):
        """Освобождение ресурсов модели синтеза речи."""
        pass