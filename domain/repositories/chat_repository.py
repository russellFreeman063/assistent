from typing import Protocol

from domain.models.chat import ChatData
from domain.models.chat_search import ChatSearchResponseData
from domain.models.chat_summary import ChatSummaryData


class ChatRepository(Protocol):
    """Универсальный контракт хранения и поиска диалогов."""

    def list_chats(self) -> list[ChatSummaryData]:
        """Возвращает краткую информацию обо всех чатах."""
        ...

    def get_chat(self, chat_id: str) -> ChatData | None:
        """Возвращает один чат вместе со всеми сообщениями."""
        ...

    def get_active_chat_id(self) -> str | None:
        """Возвращает ID активного чата."""
        ...

    def set_active_chat_id(self, chat_id: str | None) -> bool:
        """Устанавливает активный чат или очищает его."""
        ...

    def create_chat(
        self,
        chat: ChatData,
        *,
        activate: bool = True,
    ) -> None:
        """
        Создаёт чат.

        При activate=True одновременно делает его активным.
        Операция должна быть атомарной.
        """
        ...

    def save_chat(self, chat: ChatData) -> bool:
        """
        Сохраняет изменения одного существующего чата.

        Сохраняются данные чата и его сообщения.
        Операция должна быть атомарной.
        """
        ...

    def delete_chat(
        self,
        chat_id: str,
        *,
        next_active_chat_id: str | None = None,
    ) -> bool:
        """
        Удаляет чат.

        Если удаляемый чат активен, устанавливает переданный
        следующий активный чат. Обе операции атомарны.
        """
        ...

    def search_chats(
        self,
        query: str,
        *,
        search_titles: bool = True,
        search_messages: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> ChatSearchResponseData:
        """
        Ищет чаты по названиям и содержимому сообщений.

        Поиск регистронезависимый, по вхождению подстроки.
        Пагинация применяется к найденным чатам.
        """
        ...