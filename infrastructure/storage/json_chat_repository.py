import json
import logging
import uuid

from pathlib import Path

from domain.models.chat_history import ChatHistoryData


logger = logging.getLogger("voice_assistant.storage")


CURRENT_SCHEMA_VERSION = 2
DEFAULT_CHAT_TITLE = "Новый чат"


class JsonChatRepository:

    def __init__(self, file_path=None):

        if file_path is None:
            project_dir = Path(__file__).resolve().parents[2]
            file_path = project_dir / "data" / "history.json"

        self.file_path = Path(file_path)

    def load(self) -> ChatHistoryData:
        """Загрузка истории с миграцией старого формата."""

        if not self.file_path.exists():

            history = self._empty_history()
            self.save(history)

            return history

        try:
            with open(self.file_path, "r", encoding="utf-8") as file:
                raw_data = json.load(file)

            history, migrated = self._normalize(raw_data)

            if migrated:
                self.save(history)

                logger.info(
                    "История мигрирована до версии %s",
                    CURRENT_SCHEMA_VERSION
                )

            logger.info(
                "История загружена. Диалогов: %s",
                len(history["chats"])
            )

            return history

        except (json.JSONDecodeError, ValueError, TypeError) as exc:

            logger.exception("Ошибка загрузки истории")

            raise RuntimeError(
                f"Не удалось прочитать историю: {exc}"
            ) from exc

    def save(self, history: ChatHistoryData) -> None:
        """Атомарное сохранение истории."""

        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        data = {
            "schema_version": CURRENT_SCHEMA_VERSION,
            "active_chat_id": history["active_chat_id"],
            "chats": history["chats"],
        }

        temp_path = self.file_path.with_suffix(".tmp")

        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4
            )

        temp_path.replace(self.file_path)

    def _normalize(self, raw_data):
        """Проверка данных и миграция старой истории."""

        if not isinstance(raw_data, dict):
            raise ValueError("Неверный формат истории.")

        raw_chats = raw_data.get("chats")

        if not isinstance(raw_chats, list):
            raise ValueError("Отсутствует список диалогов.")

        migrated = (
            raw_data.get("schema_version") != CURRENT_SCHEMA_VERSION
        )

        chats = []

        used_chat_ids = set()
        used_message_ids = set()

        for raw_chat in raw_chats:

            if not isinstance(raw_chat, dict):
                raise ValueError("Неверный формат диалога.")

            chat_id = raw_chat.get("id")

            if (
                not isinstance(chat_id, str)
                or not chat_id
                or chat_id in used_chat_ids
            ):
                chat_id = str(uuid.uuid4())
                migrated = True

            used_chat_ids.add(chat_id)

            raw_title = raw_chat.get("title")

            if not isinstance(raw_title, str) or not raw_title.strip():
                raw_title = DEFAULT_CHAT_TITLE
                migrated = True

            raw_messages = raw_chat.get("messages", [])

            if not isinstance(raw_messages, list):
                raise ValueError(
                    f"Неверный список сообщений в чате {chat_id}."
                )

            messages = []

            for raw_message in raw_messages:

                if not isinstance(raw_message, dict):
                    raise ValueError("Неверный формат сообщения.")

                role = raw_message.get("role")
                content = raw_message.get("content")

                if role not in ("user", "assistant"):
                    raise ValueError(
                        f"Недопустимая роль сообщения: {role}"
                    )

                if not isinstance(content, str):
                    raise ValueError(
                        "Содержимое сообщения должно быть строкой."
                    )

                message_id = raw_message.get("id")

                if (
                    not isinstance(message_id, str)
                    or not message_id
                    or message_id in used_message_ids
                ):
                    message_id = str(uuid.uuid4())
                    migrated = True

                used_message_ids.add(message_id)

                messages.append({
                    "id": message_id,
                    "role": role,
                    "content": content,
                })

            title_source = raw_chat.get("title_source")

            if title_source not in ("default", "generated", "manual"):

                # Старые названия сохраняем и защищаем от
                # случайной автоматической перезаписи.
                if (
                    raw_title in ("Новый диалог", DEFAULT_CHAT_TITLE)
                    and not messages
                ):
                    raw_title = DEFAULT_CHAT_TITLE
                    title_source = "default"

                else:
                    title_source = "manual"

                migrated = True

            chats.append({
                "id": chat_id,
                "title": raw_title,
                "title_source": title_source,
                "messages": messages,
            })

        active_chat_id = raw_data.get("active_chat_id")

        valid_chat_ids = {
            chat["id"]
            for chat in chats
        }

        if active_chat_id not in valid_chat_ids:
            if active_chat_id is not None:
                migrated = True

            active_chat_id = None

        history = {
            "schema_version": CURRENT_SCHEMA_VERSION,
            "active_chat_id": active_chat_id,
            "chats": chats,
        }

        return history, migrated

    @staticmethod
    def _empty_history() -> ChatHistoryData:

        return {
            "schema_version": CURRENT_SCHEMA_VERSION,
            "active_chat_id": None,
            "chats": [],
        }