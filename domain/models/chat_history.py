from typing import TypedDict

from domain.models.chat import ChatData


class ChatHistoryData(TypedDict):
    schema_version: int
    active_chat_id: str | None
    chats: list[ChatData]