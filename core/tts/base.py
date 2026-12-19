from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class TTSAudio:
    """Результат синтеза речи."""

    audio: np.ndarray
    sample_rate: int

    def __post_init__(self):
        if not isinstance(self.audio, np.ndarray):
            raise TypeError(
                "Аудиоданные должны быть numpy.ndarray."
            )

        if type(self.sample_rate) is not int or self.sample_rate <= 0:
            raise ValueError(
                "Частота дискретизации должна быть положительным целым числом."
            )


class TTSBase(ABC):
    """Базовый интерфейс синтезатора речи."""

    @property
    def max_input_chars(self) -> int | None:
        """Максимальная длина одного фрагмента или None без ограничения."""
        return None

    @abstractmethod
    def load_model(self):
        """Загрузка модели синтеза речи."""
        pass

    @abstractmethod
    def synthesize(self, text: str) -> TTSAudio:
        """Преобразование текста в аудио."""
        pass

    @abstractmethod
    def unload_model(self):
        """Освобождение ресурсов модели синтеза речи."""
        pass