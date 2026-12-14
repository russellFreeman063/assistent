from typing import Literal, TypedDict

from domain.models.chat import ChatData


ChatBackupFormat = Literal["local-voice-assistant-chat"]

CHAT_BACKUP_FORMAT: ChatBackupFormat = "local-voice-assistant-chat"
CHAT_BACKUP_VERSION = 1


class ChatBackupData(TypedDict):
    format: ChatBackupFormat
    format_version: int
    exported_at: str
    chat: ChatData