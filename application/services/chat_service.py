import uuid

from domain.models.chat_history import ChatHistoryData
from domain.repositories.chat_history_repository import (
    ChatHistoryRepository,
)


DEFAULT_CHAT_TITLE = "Новый чат"


class ChatService:

    def __init__(self, repository: ChatHistoryRepository):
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
            raise ValueError(
                f"Недопустимая роль сообщения: {role}"
            )

        if not isinstance(content, str):
            raise TypeError(
                "Содержимое сообщения должно быть строкой."
            )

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

        if not isinstance(title, str):
            raise TypeError("Название чата должно быть строкой.")

        title = " ".join(title.split())

        if not title:
            raise ValueError(
                "Название чата не может быть пустым."
            )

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

        if chat["title_source"] != "default":
            return False

        if not isinstance(title, str):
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

    def delete_message_and_following(self, chat_id, message_id):
        """Удаляет выбранное сообщение и всю последующую часть чата."""

        chat = self.get_chat(chat_id)

        if chat is None:
            return None

        messages = chat["messages"]

        message_index = next(
            (
                index
                for index, message in enumerate(messages)
                if message["id"] == message_id
            ),
            None
        )

        if message_index is None:
            return None

        # Запоминаем положение первого пользовательского сообщения.
        first_user_index = next(
            (
                index
                for index, message in enumerate(messages)
                if message["role"] == "user"
            ),
            None
        )

        removed_messages = messages[message_index:]

        previous_title = chat["title"]
        previous_source = chat["title_source"]

        del messages[message_index:]

        # Если удалили исходный запрос, автоматически созданное
        # название больше не соответствует первому запросу.
        if (
            chat["title_source"] == "generated"
            and first_user_index is not None
            and message_index <= first_user_index
        ):
            chat["title"] = DEFAULT_CHAT_TITLE
            chat["title_source"] = "default"

        try:
            self._save()

        except Exception:
            messages.extend(removed_messages)
            chat["title"] = previous_title
            chat["title_source"] = previous_source
            raise

        return [message.copy() for message in removed_messages]

    def delete_chat(self, chat_id):
        """Удаляет чат и выбирает следующий активный."""

        chats = self.history["chats"]

        chat_index = next(
            (
                index
                for index, chat in enumerate(chats)
                if chat["id"] == chat_id
            ),
            None
        )

        if chat_index is None:
            return False

        previous_active_id = self.history["active_chat_id"]
        removed_chat = chats.pop(chat_index)

        if previous_active_id == chat_id:

            if chats:
                next_index = min(
                    chat_index,
                    len(chats) - 1
                )

                self.history["active_chat_id"] = (
                    chats[next_index]["id"]
                )

            else:
                self.history["active_chat_id"] = None

        try:
            self._save()

        except Exception:
            chats.insert(chat_index, removed_chat)
            self.history["active_chat_id"] = previous_active_id
            raise

        return True

    def edit_last_message(self, chat_id, message_id, content):
        """Редактирует только последнее сообщение, сохраняя его ID и роль."""

        chat = self.get_chat(chat_id)

        if chat is None:
            return None

        if not isinstance(content, str):
            raise TypeError("Содержимое сообщения должно быть строкой.")

        if not content.strip():
            raise ValueError("Сообщение не может быть пустым.")

        messages = chat["messages"]

        if not messages:
            return None

        message = messages[-1]

        # Защита от редактирования устаревшего или не последнего сообщения.
        if message["id"] != message_id:
            return None

        previous_content = message["content"]
        message["content"] = content

        try:
            self._save()

        except Exception:
            message["content"] = previous_content
            raise

        return message.copy()
