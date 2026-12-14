
import tempfile
import unittest

from pathlib import Path

from application.services.chat_service import ChatService
from application.services.conversation_service import ConversationService
from infrastructure.storage.json_chat_repository import JsonChatRepository


class FakeLLM:

    def __init__(self):
        self.history = []

    def set_history(self, messages):
        self.history = [
            message.copy()
            for message in messages
        ]

    def clear_history(self):
        self.history = []


class ChatOperationTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "history.json"

        self.repository = JsonChatRepository(self.path)
        self.chat_service = ChatService(self.repository)

        self.llm = FakeLLM()

        self.conversation = ConversationService(
            chat_service=self.chat_service,
            llm=self.llm
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_chat_with_messages(self):

        chat = self.chat_service.create_chat()

        messages = [
            self.chat_service.add_message(
                chat["id"], "user", "Первый запрос"
            ),
            self.chat_service.add_message(
                chat["id"], "assistant", "Первый ответ"
            ),
            self.chat_service.add_message(
                chat["id"], "user", "Второй запрос"
            ),
            self.chat_service.add_message(
                chat["id"], "assistant", "Второй ответ"
            ),
        ]

        return chat, messages

    def test_rename_chat(self):

        chat = self.chat_service.create_chat()

        result = self.chat_service.rename_chat(
            chat["id"],
            "  Мой   новый чат  "
        )

        self.assertTrue(result)
        self.assertEqual(chat["title"], "Мой новый чат")
        self.assertEqual(chat["title_source"], "manual")

        loaded = self.repository.load()

        self.assertEqual(
            loaded["chats"][0]["title"],
            "Мой новый чат"
        )

    def test_delete_message_and_all_following(self):

        chat, messages = self.create_chat_with_messages()

        self.conversation.select_chat(chat["id"])

        removed = self.conversation.delete_message_and_following(
            chat["id"],
            messages[2]["id"]
        )

        self.assertEqual(
            [message["id"] for message in removed],
            [
                messages[2]["id"],
                messages[3]["id"],
            ]
        )

        self.assertEqual(
            [message["id"] for message in chat["messages"]],
            [
                messages[0]["id"],
                messages[1]["id"],
            ]
        )

        self.assertEqual(
            self.llm.history,
            chat["messages"]
        )

        loaded = self.repository.load()

        self.assertEqual(
            len(loaded["chats"][0]["messages"]),
            2
        )

    def test_delete_first_request_resets_generated_title(self):

        chat = self.chat_service.create_chat()

        first_message = self.chat_service.add_message(
            chat["id"],
            "user",
            "Первый запрос"
        )

        self.chat_service.add_message(
            chat["id"],
            "assistant",
            "Первый ответ"
        )

        self.chat_service.set_generated_title(
            chat["id"],
            "Автоматическое название"
        )

        removed = self.chat_service.delete_message_and_following(
            chat["id"],
            first_message["id"]
        )

        self.assertEqual(len(removed), 2)
        self.assertEqual(chat["title"], "Новый чат")
        self.assertEqual(chat["title_source"], "default")
        self.assertEqual(chat["messages"], [])

    def test_delete_first_request_keeps_manual_title(self):

        chat, messages = self.create_chat_with_messages()

        self.chat_service.rename_chat(
            chat["id"],
            "Моё название"
        )

        self.chat_service.delete_message_and_following(
            chat["id"],
            messages[0]["id"]
        )

        self.assertEqual(chat["title"], "Моё название")
        self.assertEqual(chat["title_source"], "manual")

    def test_delete_active_chat_selects_next_chat(self):

        first = self.chat_service.create_chat()
        second = self.chat_service.create_chat()
        third = self.chat_service.create_chat()

        self.conversation.select_chat(second["id"])

        result = self.conversation.delete_chat(second["id"])

        self.assertTrue(result)

        self.assertEqual(
            self.chat_service.get_active_chat()["id"],
            third["id"]
        )

        self.assertEqual(
            len(self.chat_service.get_chats()),
            2
        )

    def test_delete_last_chat_clears_active_context(self):

        chat, messages = self.create_chat_with_messages()

        self.conversation.select_chat(chat["id"])

        self.assertTrue(self.llm.history)

        result = self.conversation.delete_chat(chat["id"])

        self.assertTrue(result)
        self.assertIsNone(self.chat_service.get_active_chat())
        self.assertIsNone(
            self.chat_service.history["active_chat_id"]
        )
        self.assertEqual(self.llm.history, [])

    def test_delete_inactive_chat_preserves_active_chat(self):

        first = self.chat_service.create_chat()
        second = self.chat_service.create_chat()

        message = self.chat_service.add_message(
            second["id"],
            "user",
            "Активный запрос"
        )

        self.conversation.select_chat(second["id"])

        result = self.conversation.delete_chat(first["id"])

        self.assertTrue(result)

        self.assertEqual(
            self.chat_service.get_active_chat()["id"],
            second["id"]
        )

        self.assertEqual(
            self.llm.history[0]["id"],
            message["id"]
        )

    def test_unknown_message_does_not_change_history(self):

        chat, messages = self.create_chat_with_messages()

        original_messages = [
            message.copy()
            for message in chat["messages"]
        ]

        result = self.chat_service.delete_message_and_following(
            chat["id"],
            "unknown-message-id"
        )

        self.assertIsNone(result)
        self.assertEqual(chat["messages"], original_messages)

    def test_unknown_chat_does_not_change_history(self):

        chat, _ = self.create_chat_with_messages()

        original_chats = [
            item.copy()
            for item in self.chat_service.get_chats()
        ]

        result = self.conversation.delete_chat(
            "unknown-chat-id"
        )

        self.assertFalse(result)

        self.assertEqual(
            self.chat_service.get_chats(),
            original_chats
        )


if __name__ == "__main__":
    unittest.main()
