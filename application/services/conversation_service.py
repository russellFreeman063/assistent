class ConversationService:

    def __init__(self, chat_service, llm):
        self.chat_service = chat_service
        self.llm = llm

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