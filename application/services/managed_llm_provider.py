import threading

from collections.abc import Iterator
from threading import Event

from core.llm.base import LLMBase


class ManagedLLMProvider(LLMBase):

    def __init__(self, engine_manager, engine_name="llm"):
        self.engine_manager = engine_manager
        self.engine_name = engine_name

        self._active_provider = None
        self._lock = threading.RLock()

    def generate(
        self,
        messages: list[dict[str, str]],
        cancel_event: Event,
        thinking: bool | None = None,
    ) -> Iterator[str]:

        # Получаем провайдер. Если он ещё не создан,
        # EngineManager создаст его и загрузит модель.
        with self.engine_manager.acquire(
            self.engine_name
        ) as provider:

            with self._lock:
                self._active_provider = provider

            try:
                yield from provider.generate(
                    messages,
                    cancel_event,
                    thinking=thinking,
                )

            finally:
                with self._lock:
                    if self._active_provider is provider:
                        self._active_provider = None

    def cancel_generation(self):
        """Передаёт команду отмены текущему провайдеру."""

        with self._lock:
            provider = self._active_provider

        if provider is not None:
            provider.cancel_generation()