import logging


logger = logging.getLogger("voice_assistant.conversation")


class ConversationService:

    def __init__(self, chat_service, llm, title_generator=None):
        self.chat_service = chat_service
        self.llm = llm
        self.title_generator = title_generator

    def _synchronize_context(self):
        """Восстанавливает контекст из текущего активного чата."""

        chat = self.chat_service.get_active_chat()

        if chat is None:
            self.llm.clear_history()
            return None

        self.llm.set_history(chat["messages"])

        return chat

    def select_chat(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return None

        if not self.chat_service.set_active_chat(chat_id):
            return None

        self.llm.set_history(chat["messages"])

        return chat

    def create_chat(self):

        chat = self.chat_service.create_chat()

        self.llm.clear_history()

        return chat

    def add_user_message(self, chat_id, text):
        return self.chat_service.add_message(
            chat_id,
            "user",
            text
        )

    def add_assistant_message(self, chat_id, text):
        return self.chat_service.add_message(
            chat_id,
            "assistant",
            text
        )

    def delete_message_and_following(self, chat_id, message_id):
        """Удаляет выбранное сообщение и синхронизирует активный контекст."""

        removed_messages = (
            self.chat_service.delete_message_and_following(
                chat_id,
                message_id
            )
        )

        if removed_messages is None:
            return None

        active_chat = self.chat_service.get_active_chat()

        if active_chat is not None and active_chat["id"] == chat_id:
            self.llm.set_history(active_chat["messages"])

        return removed_messages

    def delete_chat(self, chat_id):
        """Удаляет чат и синхронизирует контекст с новым активным."""

        deleted = self.chat_service.delete_chat(chat_id)

        if not deleted:
            return False

        self._synchronize_context()

        return True

    def edit_last_message(self, chat_id, message_id, content):
        """Редактирует последнее сообщение, не меняя текущий контекст LLM."""

        return self.chat_service.edit_last_message(
            chat_id,
            message_id,
            content
        )

    def prepare_generation(self, chat_id, pending_user_text=None):
        """Восстанавливает актуальный контекст перед новой генерацией."""

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            raise ValueError("Диалог не найден.")

        active_chat = self.chat_service.get_active_chat()

        if active_chat is None or active_chat["id"] != chat_id:
            raise RuntimeError(
                "Нельзя подготовить генерацию для неактивного диалога."
            )

        messages = chat["messages"]

        if pending_user_text is not None:

            if not messages:
                raise RuntimeError(
                    "В истории отсутствует пользовательский запрос."
                )

            last_message = messages[-1]

            if (
                last_message["role"] != "user"
                or last_message["content"] != pending_user_text
            ):
                raise RuntimeError(
                    "Последний запрос не совпадает с историей диалога."
                )

            # LLMEngine.generate() самостоятельно добавит текущий запрос.
            # Поэтому загружаем все предыдущие сообщения.
            messages = messages[:-1]

        self.llm.set_history(messages)

        return chat

    def prepare_regeneration(self, chat_id):
        """Удаляет последний ответ и подготавливает повторную генерацию."""

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return None

        active_chat = self.chat_service.get_active_chat()

        if active_chat is None or active_chat["id"] != chat_id:
            raise RuntimeError(
                "Нельзя повторить генерацию для неактивного диалога."
            )

        messages = chat["messages"]

        # Для повторной генерации нужны последние два сообщения:
        # пользовательский запрос и ответ ассистента.
        if len(messages) < 2:
            return None

        last_user_message = messages[-2]
        last_assistant_message = messages[-1]

        if (
            last_user_message["role"] != "user"
            or last_assistant_message["role"] != "assistant"
        ):
            return None

        user_text = last_user_message["content"]

        if not isinstance(user_text, str) or not user_text.strip():
            return None

        # Удаляем только последний ответ.
        removed = self.chat_service.delete_message_and_following(
            chat_id,
            last_assistant_message["id"]
        )

        if removed is None:
            return None

        # Готовим контекст без последнего запроса:
        # LLMEngine.generate() добавит его самостоятельно.
        self.prepare_generation(
            chat_id,
            pending_user_text=user_text
        )

        return user_text

    def generate_title_if_needed(self, chat_id):
        """Создаёт название по первому запросу, если оно ещё не задано."""

        if self.title_generator is None:
            return None

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return None

        # Не перезаписываем ручное или уже созданное название.
        if chat["title_source"] != "default":
            return None

        messages = chat["messages"]

        if not messages:
            return None

        first_message = messages[0]

        if first_message["role"] != "user":
            return None

        user_text = first_message["content"]

        if not isinstance(user_text, str) or not user_text.strip():
            return None

        try:
            title = self.title_generator.generate_title(user_text)

        except Exception:
            logger.exception(
                "Не удалось создать название диалога"
            )
            return None

        if not isinstance(title, str) or not title.strip():
            return None

        # ChatService повторно проверит title_source перед сохранением.
        saved = self.chat_service.set_generated_title(
            chat_id,
            title
        )

        if not saved:
            return None

        updated_chat = self.chat_service.get_chat(chat_id)

        if updated_chat is None:
            return None

        return updated_chat["title"]

    def cancel_title_generation(self):
        """Отменяет текущую генерацию названия."""

        if self.title_generator is None:
            return

        self.title_generator.cancel_generation()