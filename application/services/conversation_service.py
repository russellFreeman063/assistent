class ConversationService:

    def __init__(self, chat_service, llm):
        self.chat_service = chat_service
        self.llm = llm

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