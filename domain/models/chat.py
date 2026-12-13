from typing import Literal, TypedDict

from domain.models.message import MessageData


ChatTitleSource = Literal["default", "generated", "manual"]


class ChatData(TypedDict):
    id: str
    title: str
    title_source: ChatTitleSource
    messages: list[MessageData]