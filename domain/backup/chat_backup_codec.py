from typing import Protocol

from domain.models.chat_backup import ChatBackupData


class ChatBackupCodec(Protocol):
    """Контракт кодирования и декодирования резервных копий."""

    def encode(self, backup: ChatBackupData) -> str:
        ...

    def decode(self, content: str) -> object:
        ...