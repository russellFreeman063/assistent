import tempfile
import unittest

from pathlib import Path

from application.services.chat_service import ChatService
from infrastructure.storage.json_chat_repository import JsonChatRepository


class ChatServiceSearchTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "history.json"

        self.repository = JsonChatRepository(self.path)
        self.service = ChatService(self.repository)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_searches_chat_title_and_messages(self):

        chat = self.service.create_chat()

        self.service.rename_chat(
            chat["id"],
            "Настройка Qwen"
        )

        user_message = self.service.add_message(
            chat["id"],
            "user",
            "Как запустить qwen?"
        )

        assistant_message = self.service.add_message(
            chat["id"],
            "assistant",
            "Qwen работает через Ollama."
        )

        result = self.service.search_chats("QWEN")

        self.assertEqual(result["query"], "QWEN")
        self.assertEqual(result["total_count"], 1)

        chat_result = result["results"][0]

        self.assertEqual(chat_result["chat"]["id"], chat["id"])
        self.assertEqual(chat_result["match_count"], 3)

        matches = chat_result["matches"]

        title_text = "Настройка Qwen"
        user_text = "Как запустить qwen?"
        assistant_text = "Qwen работает через Ollama."

        self.assertEqual(
            matches[0]["match_start"],
            title_text.index("Qwen")
        )
        self.assertEqual(
            matches[0]["match_end"],
            title_text.index("Qwen") + len("Qwen")
        )

        self.assertEqual(
            matches[1]["match_start"],
            user_text.index("qwen")
        )
        self.assertEqual(
            matches[1]["match_end"],
            user_text.index("qwen") + len("qwen")
        )

        self.assertEqual(matches[2]["match_start"], 0)
        self.assertEqual(matches[2]["match_end"], len("Qwen"))

        self.assertEqual(matches[0]["field"], "title")

        self.assertEqual(matches[1]["field"], "message")
        self.assertEqual(matches[1]["message_id"], user_message["id"])
        self.assertEqual(matches[1]["role"], "user")

        self.assertEqual(matches[2]["field"], "message")
        self.assertEqual(
            matches[2]["message_id"],
            assistant_message["id"]
        )
        self.assertEqual(matches[2]["role"], "assistant")

    def test_search_filters_title_and_messages(self):

        chat = self.service.create_chat()

        self.service.rename_chat(
            chat["id"],
            "Ollama инструкции"
        )

        message = self.service.add_message(
            chat["id"],
            "user",
            "Проблема с Ollama"
        )

        title_result = self.service.search_chats(
            "ollama",
            search_titles=True,
            search_messages=False,
        )

        self.assertEqual(title_result["total_count"], 1)
        self.assertEqual(
            title_result["results"][0]["matches"][0]["field"],
            "title"
        )

        message_result = self.service.search_chats(
            "ollama",
            search_titles=False,
            search_messages=True,
        )

        self.assertEqual(message_result["total_count"], 1)

        match = message_result["results"][0]["matches"][0]

        self.assertEqual(match["field"], "message")
        self.assertEqual(match["message_id"], message["id"])

    def test_search_forwards_pagination_and_empty_query(self):

        chats = []

        for index in range(3):

            chat = self.service.create_chat()

            self.service.rename_chat(
                chat["id"],
                f"Python проект {index}"
            )

            chats.append(chat)

        result = self.service.search_chats(
            "python",
            limit=1,
            offset=1,
        )

        self.assertEqual(result["total_count"], 3)
        self.assertEqual(result["limit"], 1)
        self.assertEqual(result["offset"], 1)
        self.assertEqual(len(result["results"]), 1)

        self.assertEqual(
            result["results"][0]["chat"]["id"],
            chats[1]["id"]
        )

        empty_result = self.service.search_chats("   ")

        self.assertEqual(empty_result["total_count"], 0)
        self.assertEqual(empty_result["results"], [])


if __name__ == "__main__":
    unittest.main()