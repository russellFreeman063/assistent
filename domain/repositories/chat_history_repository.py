from typing import Protocol

from domain.models.chat_history import ChatHistoryData


class ChatHistoryRepository(Protocol):
    """Временный контракт хранения всей истории целиком."""

    def load(self) -> ChatHistoryData:
        ...

    def save(self, history: ChatHistoryData) -> None:
        ...