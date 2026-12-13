from abc import ABC, abstractmethod


class RecognizerBase(ABC):

    @abstractmethod
    def load_model(self):
        """Загрузка модели распознавания речи."""
        pass

    @abstractmethod
    def recognize(self, audio):
        """Распознавание речи из аудио."""
        pass