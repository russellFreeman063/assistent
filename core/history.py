
import json
import uuid
import logging

from pathlib import Path

logger = logging.getLogger("voice_assistant.history")


class HistoryStore:

    def __init__(self):
        project_dir = Path(__file__).resolve().parent.parent

        self.data_dir = project_dir / "data"
        self.file_path = self.data_dir / "history.json"

        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.data = {
            "active_chat_id": None,
            "chats": []
        }

        self.load()

    def load(self):
        """Загрузка истории из JSON."""

        if not self.file_path.exists():
            self.save()
            return

        try:
            with open(self.file_path, "r", encoding="utf-8") as file:
                data = json.load(file)

            if not isinstance(data, dict):
                raise ValueError("Неверный формат истории.")

            if not isinstance(data.get("chats"), list):
                raise ValueError("Отсутствует список диалогов.")

            self.data = {
                "active_chat_id": data.get("active_chat_id"),
                "chats": data["chats"]
            }

            logger.info(
                "История загружена. Количество диалогов: %s",
                len(self.data["chats"])
            )

        except (json.JSONDecodeError, ValueError) as exc:

            logger.exception("Ошибка загрузки истории диалогов")

            raise RuntimeError(
                f"Не удалось прочитать историю: {exc}"
            ) from exc

    def save(self):
        """Безопасное сохранение истории."""

        self.data_dir.mkdir(parents=True, exist_ok=True)

        temp_path = self.file_path.with_suffix(".tmp")

        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(
                self.data,
                file,
                ensure_ascii=False,
                indent=4
            )

        temp_path.replace(self.file_path)

        logger.info("История диалогов успешно сохранена")

    def create_chat(self):
        """Создание нового диалога."""

        chat_id = str(uuid.uuid4())

        chat = {
            "id": chat_id,
            "title": "Новый диалог",
            "messages": []
        }

        self.data["chats"].append(chat)
        self.data["active_chat_id"] = chat_id

        self.save()

        logger.info("Создан новый диалог")

        return chat

    def get_chat(self, chat_id):
        """Получение диалога по ID."""

        for chat in self.data["chats"]:
            if chat["id"] == chat_id:
                return chat

        return None

    def get_active_chat(self):
        """Получение текущего диалога."""

        return self.get_chat(
            self.data["active_chat_id"]
        )

    def set_active_chat(self, chat_id):
        """Выбор активного диалога."""

        if self.get_chat(chat_id) is None:
            return False

        self.data["active_chat_id"] = chat_id
        self.save()
        logger.info("Выбран активный диалог")

        return True

    def add_message(self, chat_id, role, content):
        """Добавление сообщения в историю."""

        chat = self.get_chat(chat_id)

        if chat is None:
            return False

        chat["messages"].append({
            "role": role,
            "content": content
        })

        # Первое сообщение пользователя становится названием.
        if role == "user" and chat["title"] == "Новый диалог":
            chat["title"] = content[:40]

        self.save()

        logger.info("Сообщение добавлено в историю")

        return True

    def get_chats(self):
        """Получение всех диалогов."""

        return self.data["chats"]
