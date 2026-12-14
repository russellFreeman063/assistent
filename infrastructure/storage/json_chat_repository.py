import json
import logging
import uuid

from pathlib import Path

from domain.models.chat_history import ChatHistoryData
from domain.models.chat import ChatData
from domain.models.chat_search import ChatSearchResponseData
from domain.models.chat_summary import ChatSummaryData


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

    def list_chats(self) -> list[ChatSummaryData]:
        """Возвращает краткую информацию обо всех чатах."""

        history = self.load()

        return [
            {
                "id": chat["id"],
                "title": chat["title"],
                "title_source": chat["title_source"],
                "message_count": len(chat["messages"]),
            }
            for chat in history["chats"]
        ]

    def get_chat(self, chat_id: str) -> ChatData | None:
        """Возвращает один чат вместе с сообщениями."""

        history = self.load()

        for chat in history["chats"]:
            if chat["id"] == chat_id:
                return chat

        return None

    def get_active_chat_id(self) -> str | None:
        """Возвращает ID активного чата."""

        history = self.load()
        return history["active_chat_id"]

    def set_active_chat_id(self, chat_id: str | None) -> bool:
        """Устанавливает активный чат или очищает его."""

        history = self.load()

        if chat_id is not None:

            if not any(
                chat["id"] == chat_id
                for chat in history["chats"]
            ):
                return False

        if history["active_chat_id"] == chat_id:
            return True

        history["active_chat_id"] = chat_id

        self.save(history)

        return True

    @staticmethod
    def _prepare_chat(
        chat,
        existing_chats,
        exclude_chat_id=None,
    ):
        """Проверяет и подготавливает данные одного чата."""

        if not isinstance(chat, dict):
            raise TypeError("Данные чата должны быть словарём.")

        chat_id = chat.get("id")

        if not isinstance(chat_id, str) or not chat_id:
            raise ValueError("Некорректный ID чата.")

        for existing in existing_chats:
            if (
                existing["id"] != exclude_chat_id
                and existing["id"] == chat_id
            ):
                raise ValueError("Чат с таким ID уже существует.")

        title = chat.get("title")

        if not isinstance(title, str) or not title.strip():
            raise ValueError("Некорректное название чата.")

        title_source = chat.get("title_source")

        if title_source not in ("default", "generated", "manual"):
            raise ValueError("Некорректный источник названия чата.")

        messages = chat.get("messages")

        if not isinstance(messages, list):
            raise ValueError("Список сообщений должен быть списком.")

        used_message_ids = {
            message["id"]
            for existing in existing_chats
            if existing["id"] != exclude_chat_id
            for message in existing["messages"]
        }

        prepared_messages = []

        for message in messages:

            if not isinstance(message, dict):
                raise ValueError("Некорректный формат сообщения.")

            message_id = message.get("id")
            role = message.get("role")
            content = message.get("content")

            if not isinstance(message_id, str) or not message_id:
                raise ValueError("Некорректный ID сообщения.")

            if message_id in used_message_ids:
                raise ValueError("ID сообщения уже используется.")

            if role not in ("user", "assistant"):
                raise ValueError("Недопустимая роль сообщения.")

            if not isinstance(content, str):
                raise ValueError(
                    "Содержимое сообщения должно быть строкой."
                )

            used_message_ids.add(message_id)

            prepared_messages.append({
                "id": message_id,
                "role": role,
                "content": content,
            })

        return {
            "id": chat_id,
            "title": title,
            "title_source": title_source,
            "messages": prepared_messages,
        }

    def create_chat(
        self,
        chat: ChatData,
        *,
        activate: bool = True,
    ) -> None:
        """Создаёт новый чат."""

        if not isinstance(activate, bool):
            raise TypeError("activate должен быть bool.")

        history = self.load()

        prepared_chat = self._prepare_chat(
            chat,
            history["chats"],
        )

        history["chats"].append(prepared_chat)

        if activate:
            history["active_chat_id"] = prepared_chat["id"]

        self.save(history)

    def save_chat(self, chat: ChatData) -> bool:
        """Сохраняет изменения одного существующего чата."""

        if not isinstance(chat, dict):
            raise TypeError("Данные чата должны быть словарём.")

        chat_id = chat.get("id")

        history = self.load()

        chat_index = next(
            (
                index
                for index, existing in enumerate(history["chats"])
                if existing["id"] == chat_id
            ),
            None
        )

        if chat_index is None:
            return False

        prepared_chat = self._prepare_chat(
            chat,
            history["chats"],
            exclude_chat_id=chat_id,
        )

        history["chats"][chat_index] = prepared_chat

        self.save(history)

        return True

    def delete_chat(
        self,
        chat_id: str,
        *,
        next_active_chat_id: str | None = None,
    ) -> bool:
        """Удаляет один чат и при необходимости меняет активный."""

        history = self.load()

        chat_index = next(
            (
                index
                for index, chat in enumerate(history["chats"])
                if chat["id"] == chat_id
            ),
            None
        )

        if chat_index is None:
            return False

        was_active = history["active_chat_id"] == chat_id

        if was_active and next_active_chat_id is not None:

            valid_next_chat = any(
                chat["id"] == next_active_chat_id
                for chat in history["chats"]
                if chat["id"] != chat_id
            )

            if not valid_next_chat:
                return False

        del history["chats"][chat_index]

        if was_active:
            history["active_chat_id"] = next_active_chat_id

        self.save(history)

        return True

    @staticmethod
    def _find_match(text, query):
        """Находит первое совпадение без учёта регистра Unicode."""

        folded_text = text.casefold()
        folded_query = query.casefold()

        position = folded_text.find(folded_query)

        if position == -1:
            return None

        # Сопоставляем позиции casefold-строки с исходной строкой.
        original_positions = []

        for index, character in enumerate(text):
            original_positions.extend(
                [index] * len(character.casefold())
            )

        start = original_positions[position]
        end = original_positions[
            position + len(folded_query) - 1
        ] + 1

        return start, end

    @staticmethod
    def _make_snippet(text, start, end, context=55):
        """Создаёт фрагмент текста вокруг совпадения."""

        left = max(0, start - context)
        right = min(len(text), end + context)

        snippet = text[left:right]

        if left > 0:
            snippet = "…" + snippet

        if right < len(text):
            snippet += "…"

        return snippet

    def search_chats(
        self,
        query: str,
        *,
        search_titles: bool = True,
        search_messages: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> ChatSearchResponseData:
        """Ищет чаты по названию и содержимому сообщений."""

        if not isinstance(query, str):
            raise TypeError("Поисковый запрос должен быть строкой.")

        if type(limit) is not int or limit <= 0:
            raise ValueError("limit должен быть положительным числом.")

        if type(offset) is not int or offset < 0:
            raise ValueError("offset не может быть отрицательным.")

        if not isinstance(search_titles, bool):
            raise TypeError("search_titles должен быть bool.")

        if not isinstance(search_messages, bool):
            raise TypeError("search_messages должен быть bool.")

        query = query.strip()

        history = self.load()

        matched_chats = []

        if query and (search_titles or search_messages):

            for chat in history["chats"]:

                matches = []

                if search_titles:

                    title_match = self._find_match(
                        chat["title"],
                        query
                    )

                    if title_match is not None:

                        start, end = title_match

                        matches.append({
                            "field": "title",
                            "message_id": None,
                            "role": None,
                            "snippet": self._make_snippet(
                                chat["title"],
                                start,
                                end,
                            ),
                            "match_start": start,
                            "match_end": end,
                        })

                if search_messages:

                    for message in chat["messages"]:

                        message_match = self._find_match(
                            message["content"],
                            query
                        )

                        if message_match is None:
                            continue

                        start, end = message_match

                        matches.append({
                            "field": "message",
                            "message_id": message["id"],
                            "role": message["role"],
                            "snippet": self._make_snippet(
                                message["content"],
                                start,
                                end,
                            ),
                            "match_start": start,
                            "match_end": end,
                        })

                if matches:

                    matched_chats.append({
                        "chat": {
                            "id": chat["id"],
                            "title": chat["title"],
                            "title_source": chat["title_source"],
                            "message_count": len(chat["messages"]),
                        },
                        "match_count": len(matches),
                        "matches": matches,
                    })

        total_count = len(matched_chats)

        return {
            "query": query,
            "total_count": total_count,
            "limit": limit,
            "offset": offset,
            "results": matched_chats[offset:offset + limit],
        }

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