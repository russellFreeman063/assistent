import json

from domain.models.chat_backup import ChatBackupData


class JsonChatBackupCodec:

    def encode(self, backup: ChatBackupData) -> str:
        """Преобразует резервную копию в JSON."""

        return json.dumps(
            backup,
            ensure_ascii=False,
            indent=4,
            allow_nan=False,
        )

    def decode(self, content: str) -> object:
        """Читает данные резервной копии из JSON."""

        try:
            return json.loads(content)

        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Некорректный JSON-файл: {exc}"
            ) from exc