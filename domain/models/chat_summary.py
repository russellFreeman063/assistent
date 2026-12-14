from typing import TypedDict

from domain.models.chat import ChatTitleSource


class ChatSummaryData(TypedDict):
    id: str
    title: str
    title_source: ChatTitleSource
    message_count: int