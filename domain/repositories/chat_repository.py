from typing import Protocol

from domain.models.chat_history import ChatHistoryData


class ChatRepository(Protocol):

    def load(self) -> ChatHistoryData:
        ...

    def save(self, history: ChatHistoryData) -> None:
        ...