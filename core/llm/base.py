from abc import ABC, abstractmethod
from collections.abc import Iterator


class LLMBase(ABC):
    @abstractmethod
    def generate(
        self,
        messages: list[dict[str, str]],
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