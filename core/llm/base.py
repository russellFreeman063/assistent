from abc import ABC, abstractmethod
from collections.abc import Iterator
from threading import Event


class LLMBase(ABC):
    @abstractmethod
    def generate(
        self,
        messages: list[dict[str, str]],
        cancel_event: Event,
        *,
        thinking: bool | None = None,
    ) -> Iterator[str]:
        """
        Генерирует ответ на основе переданной истории сообщений.

        Возвращает поток текстовых фрагментов.
        """
        pass

    @abstractmethod
    def cancel_generation(self):
        """
        Отменяет текущую генерацию, если она выполняется.
        """
        pass

    def load_model(self):
        """
        Загружает модель или подготавливает ресурсы провайдера.

        По умолчанию ничего не делает.
        Провайдеры с локальными моделями переопределяют этот метод.
        """
        return None

    def unload_model(self):
        """
        Освобождает ресурсы провайдера.

        По умолчанию ничего не делает.
        """
        return None