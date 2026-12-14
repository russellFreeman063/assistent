from typing import Literal, TypedDict

from domain.models.chat_summary import ChatSummaryData
from domain.models.message import MessageRole


class ChatSearchMatchData(TypedDict):
    field: Literal["title", "message"]
    message_id: str | None
    role: MessageRole | None
    snippet: str
    match_start: int
    match_end: int


class ChatSearchResultData(TypedDict):
    chat: ChatSummaryData
    match_count: int
    matches: list[ChatSearchMatchData]


class ChatSearchResponseData(TypedDict):
    query: str
    total_count: int
    limit: int
    offset: int
    results: list[ChatSearchResultData]