from typing import Literal, TypedDict


MessageRole = Literal["user", "assistant"]


class MessageData(TypedDict):
    id: str
    role: MessageRole
    content: str