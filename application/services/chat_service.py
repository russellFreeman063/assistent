import uuid

from domain.models.chat_history import ChatHistoryData
from domain.repositories.chat_repository import ChatRepository


DEFAULT_CHAT_TITLE = "Новый чат"


class ChatService:

    def __init__(self, repository: ChatRepository):

        self.repository = repository
        self.history: ChatHistoryData = repository.load()

    def _save(self):
        self.repository.save(self.history)

    def get_chats(self):
        return self.history["chats"]

    def get_chat(self, chat_id):
        for chat in self.history["chats"]:

            if chat["id"] == chat_id:
                return chat

        return None

    def get_active_chat(self):
        return self.get_chat(
            self.history["active_chat_id"]
        )

    def create_chat(self):

        chat = {
            "id": str(uuid.uuid4()),
            "title": DEFAULT_CHAT_TITLE,
            "title_source": "default",
            "messages": [],
        }

        previous_active_id = self.history["active_chat_id"]

        self.history["chats"].append(chat)
        self.history["active_chat_id"] = chat["id"]

        try:
            self._save()

        except Exception:
            self.history["chats"].remove(chat)
            self.history["active_chat_id"] = previous_active_id
            raise

        return chat

    def set_active_chat(self, chat_id):

        if self.get_chat(chat_id) is None:
            return False

        previous_id = self.history["active_chat_id"]

        self.history["active_chat_id"] = chat_id

        try:
            self._save()

        except Exception:
            self.history["active_chat_id"] = previous_id
            raise

        return True

    def add_message(self, chat_id, role, content):

        if role not in ("user", "assistant"):
            raise ValueError(f"Недопустимая роль сообщения: {role}")

        if not isinstance(content, str):
            raise TypeError("Содержимое сообщения должно быть строкой.")

        chat = self.get_chat(chat_id)

        if chat is None:
            return None

        message = {
            "id": str(uuid.uuid4()),
            "role": role,
            "content": content,
        }

        chat["messages"].append(message)

        try:
            self._save()

        except Exception:
            chat["messages"].pop()
            raise

        return message

    def rename_chat(self, chat_id, title):

        chat = self.get_chat(chat_id)

        if chat is None:
            return False

        title = " ".join(title.split())

        if not title:
            raise ValueError("Название чата не может быть пустым.")

        previous_title = chat["title"]
        previous_source = chat["title_source"]

        chat["title"] = title
        chat["title_source"] = "manual"

        try:
            self._save()

        except Exception:
            chat["title"] = previous_title
            chat["title_source"] = previous_source
            raise

        return True

    def set_generated_title(self, chat_id, title):

        chat = self.get_chat(chat_id)

        if chat is None:
            return False

        # Пользовательское или уже созданное название не заменяем.
        if chat["title_source"] != "default":
            return False

        title = " ".join(title.split())

        if not title:
            return False

        previous_title = chat["title"]
        previous_source = chat["title_source"]

        chat["title"] = title
        chat["title_source"] = "generated"

        try:
            self._save()

        except Exception:
            chat["title"] = previous_title
            chat["title_source"] = previous_source
            raise

        return True