class ChatService:

    def __init__(self, history):
        self.history = history

    def get_chats(self):
        return self.history.get_chats()

    def get_chat(self, chat_id):
        return self.history.get_chat(chat_id)

    def get_active_chat(self):
        return self.history.get_active_chat()

    def create_chat(self):
        return self.history.create_chat()

    def set_active_chat(self, chat_id):
        return self.history.set_active_chat(chat_id)

    def add_message(self, chat_id, role, content):
        return self.history.add_message(
            chat_id,
            role,
            content
        )