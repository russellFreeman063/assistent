import uuid

from domain.models.chat import ChatData
from domain.models.chat_search import ChatSearchResponseData
from domain.models.chat_summary import ChatSummaryData
from domain.models.message import MessageData, MessageRole
from domain.repositories.chat_repository import ChatRepository


DEFAULT_CHAT_TITLE = "Новый чат"


class ChatService:

    def __init__(self, repository: ChatRepository):
        self.repository = repository

    def get_chats(self) -> list[ChatSummaryData]:
        """Возвращает краткую информацию обо всех чатах."""

        return self.repository.list_chats()

    def get_chat(self, chat_id: str) -> ChatData | None:
        """Возвращает один чат вместе с сообщениями."""

        return self.repository.get_chat(chat_id)

    def get_active_chat(self) -> ChatData | None:
        """Возвращает активный чат."""

        active_chat_id = self.repository.get_active_chat_id()

        if active_chat_id is None:
            return None

        return self.repository.get_chat(active_chat_id)

    def import_chat(self, source_chat: ChatData) -> ChatData:
        """
        Создаёт новый чат из импортированных данных.

        ID исходного чата и сообщений не сохраняются:
        для всех объектов генерируются новые ID.
        """

        if not isinstance(source_chat, dict):
            raise TypeError("Данные импортируемого чата должны быть словарём.")

        title = source_chat.get("title")
        title_source = source_chat.get("title_source")
        source_messages = source_chat.get("messages")

        if not isinstance(title, str) or not title.strip():
            raise ValueError("Некорректное название импортируемого чата.")

        if title_source not in ("default", "generated", "manual"):
            raise ValueError("Некорректный источник названия чата.")

        if not isinstance(source_messages, list):
            raise ValueError("Список сообщений должен быть списком.")

        imported_messages = []

        for message in source_messages:

            if not isinstance(message, dict):
                raise ValueError("Некорректный формат импортируемого сообщения.")

            role = message.get("role")
            content = message.get("content")

            if role not in ("user", "assistant"):
                raise ValueError("Недопустимая роль импортируемого сообщения.")

            if not isinstance(content, str):
                raise ValueError("Содержимое сообщения должно быть строкой.")

            imported_messages.append({
                "id": str(uuid.uuid4()),
                "role": role,
                "content": content,
            })

        imported_chat: ChatData = {
            "id": str(uuid.uuid4()),
            "title": title,
            "title_source": title_source,
            "messages": imported_messages,
        }

        self.repository.create_chat(
            imported_chat,
            activate=True,
        )

        saved_chat = self.repository.get_chat(imported_chat["id"])

        if saved_chat is None:
            raise RuntimeError(
                "Не удалось получить импортированный чат из хранилища."
            )

        return saved_chat
    
    def create_chat(self) -> ChatData:
        """Создаёт новый чат и делает его активным."""

        chat: ChatData = {
            "id": str(uuid.uuid4()),
            "title": DEFAULT_CHAT_TITLE,
            "title_source": "default",
            "messages": [],
        }

        self.repository.create_chat(chat)

        saved_chat = self.repository.get_chat(chat["id"])

        if saved_chat is None:
            raise RuntimeError(
                "Не удалось получить созданный чат из хранилища."
            )

        return saved_chat

    def set_active_chat(self, chat_id: str) -> bool:
        """Устанавливает активный чат."""

        return self.repository.set_active_chat_id(chat_id)

    def add_message(
        self,
        chat_id: str,
        role: MessageRole,
        content: str,
    ) -> MessageData | None:

        if role not in ("user", "assistant"):
            raise ValueError(
                f"Недопустимая роль сообщения: {role}"
            )

        if not isinstance(content, str):
            raise TypeError(
                "Содержимое сообщения должно быть строкой."
            )

        chat = self.repository.get_chat(chat_id)

        if chat is None:
            return None

        message: MessageData = {
            "id": str(uuid.uuid4()),
            "role": role,
            "content": content,
        }

        chat["messages"].append(message)

        if not self.repository.save_chat(chat):
            return None

        return message.copy()

    def rename_chat(self, chat_id: str, title: str) -> bool:

        chat = self.repository.get_chat(chat_id)

        if chat is None:
            return False

        if not isinstance(title, str):
            raise TypeError("Название чата должно быть строкой.")

        title = " ".join(title.split())

        if not title:
            raise ValueError(
                "Название чата не может быть пустым."
            )

        chat["title"] = title
        chat["title_source"] = "manual"

        return self.repository.save_chat(chat)

    def set_generated_title(self, chat_id: str, title: str) -> bool:

        chat = self.repository.get_chat(chat_id)

        if chat is None:
            return False

        if chat["title_source"] != "default":
            return False

        if not isinstance(title, str):
            return False

        title = " ".join(title.split())

        if not title:
            return False

        chat["title"] = title
        chat["title_source"] = "generated"

        return self.repository.save_chat(chat)

    def delete_message_and_following(
        self,
        chat_id: str,
        message_id: str,
    ) -> list[MessageData] | None:
        """Удаляет выбранное сообщение и всю последующую часть чата."""

        chat = self.repository.get_chat(chat_id)

        if chat is None:
            return None

        messages = chat["messages"]

        message_index = next(
            (
                index
                for index, message in enumerate(messages)
                if message["id"] == message_id
            ),
            None,
        )

        if message_index is None:
            return None

        first_user_index = next(
            (
                index
                for index, message in enumerate(messages)
                if message["role"] == "user"
            ),
            None,
        )

        removed_messages = [
            message.copy()
            for message in messages[message_index:]
        ]

        del messages[message_index:]

        # Если удалили первый пользовательский запрос,
        # автоматически созданное название больше не подходит.
        if (
            chat["title_source"] == "generated"
            and first_user_index is not None
            and message_index <= first_user_index
        ):
            chat["title"] = DEFAULT_CHAT_TITLE
            chat["title_source"] = "default"

        if not self.repository.save_chat(chat):
            return None

        return removed_messages

    def delete_chat(self, chat_id: str) -> bool:
        """Удаляет чат и выбирает следующий активный."""

        chats = self.repository.list_chats()

        chat_index = next(
            (
                index
                for index, chat in enumerate(chats)
                if chat["id"] == chat_id
            ),
            None,
        )

        if chat_index is None:
            return False

        next_active_chat_id = None

        if self.repository.get_active_chat_id() == chat_id:

            remaining_chats = [
                chat
                for chat in chats
                if chat["id"] != chat_id
            ]

            if remaining_chats:
                next_index = min(
                    chat_index,
                    len(remaining_chats) - 1,
                )

                next_active_chat_id = remaining_chats[next_index]["id"]

        return self.repository.delete_chat(
            chat_id,
            next_active_chat_id=next_active_chat_id,
        )

    def edit_last_message(
        self,
        chat_id: str,
        message_id: str,
        content: str,
    ) -> MessageData | None:
        """Редактирует только последнее сообщение, сохраняя ID и роль."""

        chat = self.repository.get_chat(chat_id)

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

        if message["id"] != message_id:
            return None

        message["content"] = content

        if not self.repository.save_chat(chat):
            return None

        return message.copy()

    def search_chats(
        self,
        query: str,
        *,
        search_titles: bool = True,
        search_messages: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> ChatSearchResponseData:
        """Ищет чаты по названиям и содержимому сообщений."""

        return self.repository.search_chats(
            query,
            search_titles=search_titles,
            search_messages=search_messages,
            limit=limit,
            offset=offset,
        )