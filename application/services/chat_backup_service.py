import re
import uuid

from datetime import datetime, timezone
from pathlib import Path

from application.services.chat_service import ChatService
from domain.backup.chat_backup_codec import ChatBackupCodec
from domain.models.chat import ChatData
from domain.models.chat_backup import (
    CHAT_BACKUP_FORMAT,
    CHAT_BACKUP_VERSION,
    ChatBackupData,
)


class ChatBackupError(ValueError):
    """Ошибка создания или чтения резервной копии."""


class ChatBackupService:

    def __init__(
        self,
        chat_service: ChatService,
        codec: ChatBackupCodec,
    ):
        self.chat_service = chat_service
        self.codec = codec

    @staticmethod
    def _safe_filename_title(title: str) -> str:
        """Подготавливает название чата для имени файла Windows."""

        title = re.sub(
            r'[<>:"/\\|?*\x00-\x1f]',
            "_",
            title,
        )

        title = re.sub(r"\s+", "_", title)
        title = title.strip(" ._")
        title = title[:80].rstrip(" ._")

        if not title:
            title = "chat"

        reserved_names = {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{index}" for index in range(1, 10)),
            *(f"LPT{index}" for index in range(1, 10)),
        }

        if title.split(".")[0].upper() in reserved_names:
            title = f"_{title}"

        return title

    def get_suggested_filename(
        self,
        chat_id: str,
        now: datetime | None = None,
    ) -> str:
        """Формирует предлагаемое имя файла резервной копии."""

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            raise ChatBackupError("Чат не найден.")

        if now is None:
            now = datetime.now().astimezone()

        timestamp = now.strftime("%Y-%m-%d_%H-%M-%S")
        safe_title = self._safe_filename_title(chat["title"])

        return f"{timestamp}_{safe_title}.chatbackup.json"

    def export_chat(
        self,
        chat_id: str,
        file_path: str | Path,
    ) -> Path:
        """Экспортирует один чат в отдельный файл."""

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            raise ChatBackupError("Не удалось экспортировать чат: чат не найден.")

        backup: ChatBackupData = {
            "format": CHAT_BACKUP_FORMAT,
            "format_version": CHAT_BACKUP_VERSION,
            "exported_at": datetime.now(timezone.utc).isoformat(
                timespec="seconds"
            ),
            "chat": {
                "id": chat["id"],
                "title": chat["title"],
                "title_source": chat["title_source"],
                "messages": [
                    message.copy()
                    for message in chat["messages"]
                ],
            },
        }

        try:
            content = self.codec.encode(backup)

        except (TypeError, ValueError) as exc:
            raise ChatBackupError(
                f"Не удалось сформировать резервную копию: {exc}"
            ) from exc

        if not isinstance(content, str):
            raise ChatBackupError(
                "Кодек вернул некорректное содержимое резервной копии."
            )

        destination = Path(file_path)

        if not destination.name:
            raise ChatBackupError("Не указано имя файла резервной копии.")

        if destination.exists() and destination.is_dir():
            raise ChatBackupError(
                "Вместо файла указана папка."
            )

        temporary_path = destination.with_name(
            f".{destination.name}.{uuid.uuid4().hex}.tmp"
        )

        try:
            destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            temporary_path.write_text(
                content,
                encoding="utf-8",
            )

            # Сначала полностью записываем временный файл,
            # затем заменяем им целевой файл.
            temporary_path.replace(destination)

        except OSError as exc:
            raise ChatBackupError(
                f"Не удалось сохранить резервную копию: {exc}"
            ) from exc

        finally:
            if temporary_path.exists():
                temporary_path.unlink()

        return destination

    def import_chat(self, file_path: str | Path) -> ChatData:
        """Проверяет резервную копию и импортирует чат как новый."""

        source = Path(file_path)

        try:
            content = source.read_text(encoding="utf-8")

        except (OSError, UnicodeError) as exc:
            raise ChatBackupError(
                f"Не удалось прочитать файл резервной копии: {exc}"
            ) from exc

        try:
            backup = self.codec.decode(content)

        except (TypeError, ValueError) as exc:
            raise ChatBackupError(
                f"Не удалось разобрать резервную копию: {exc}"
            ) from exc

        source_chat = self._validate_backup(backup)

        return self.chat_service.import_chat(source_chat)

    @staticmethod
    def _validate_backup(backup: object) -> ChatData:
        """Проверяет формат и содержимое резервной копии."""

        if not isinstance(backup, dict):
            raise ChatBackupError(
                "Корень резервной копии должен быть объектом."
            )

        if backup.get("format") != CHAT_BACKUP_FORMAT:
            raise ChatBackupError(
                "Неизвестный формат резервной копии."
            )

        version = backup.get("format_version")

        if type(version) is not int:
            raise ChatBackupError(
                "Некорректная версия резервной копии."
            )

        if version != CHAT_BACKUP_VERSION:
            raise ChatBackupError(
                f"Версия резервной копии {version} не поддерживается."
            )

        exported_at = backup.get("exported_at")

        if not isinstance(exported_at, str):
            raise ChatBackupError(
                "Отсутствует дата создания резервной копии."
            )

        try:
            timestamp = datetime.fromisoformat(
                exported_at.replace("Z", "+00:00")
            )

        except ValueError as exc:
            raise ChatBackupError(
                "Некорректная дата резервной копии."
            ) from exc

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ChatBackupError(
                "Дата резервной копии должна содержать часовой пояс."
            )

        raw_chat = backup.get("chat")

        if not isinstance(raw_chat, dict):
            raise ChatBackupError(
                "В резервной копии отсутствуют данные чата."
            )

        chat_id = raw_chat.get("id")
        title = raw_chat.get("title")
        title_source = raw_chat.get("title_source")
        raw_messages = raw_chat.get("messages")

        if not isinstance(chat_id, str) or not chat_id.strip():
            raise ChatBackupError("Некорректный ID исходного чата.")

        if not isinstance(title, str) or not title.strip():
            raise ChatBackupError("Некорректное название чата.")

        if title_source not in ("default", "generated", "manual"):
            raise ChatBackupError(
                "Некорректный источник названия чата."
            )

        if not isinstance(raw_messages, list):
            raise ChatBackupError(
                "Список сообщений должен быть списком."
            )

        messages = []
        used_message_ids = set()

        for index, raw_message in enumerate(raw_messages):

            if not isinstance(raw_message, dict):
                raise ChatBackupError(
                    f"Сообщение {index + 1} имеет неверный формат."
                )

            message_id = raw_message.get("id")
            role = raw_message.get("role")
            content = raw_message.get("content")

            if (
                not isinstance(message_id, str)
                or not message_id.strip()
            ):
                raise ChatBackupError(
                    f"У сообщения {index + 1} некорректный ID."
                )

            if message_id in used_message_ids:
                raise ChatBackupError(
                    "В резервной копии обнаружены повторяющиеся ID сообщений."
                )

            if role not in ("user", "assistant"):
                raise ChatBackupError(
                    f"У сообщения {index + 1} недопустимая роль."
                )

            if not isinstance(content, str):
                raise ChatBackupError(
                    f"Содержимое сообщения {index + 1} должно быть строкой."
                )

            used_message_ids.add(message_id)

            messages.append({
                "id": message_id,
                "role": role,
                "content": content,
            })

        return {
            "id": chat_id,
            "title": title,
            "title_source": title_source,
            "messages": messages,
        }