import tempfile
import unittest

from pathlib import Path

from infrastructure.storage.json_chat_repository import (
    JsonChatRepository,
)


class JsonChatRepositoryTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.path = Path(self.temp_dir.name) / "history.json"

        self.repository = JsonChatRepository(self.path)

        self.repository.load()

    def tearDown(self):
        self.temp_dir.cleanup()

    @staticmethod
    def make_chat(chat_id, title, messages=None):

        return {
            "id": chat_id,
            "title": title,
            "title_source": "manual",
            "messages": messages or [],
        }

    @staticmethod
    def make_message(message_id, role, content):

        return {
            "id": message_id,
            "role": role,
            "content": content,
        }

    def test_list_chats_returns_summaries(self):

        self.repository.create_chat(
            self.make_chat(
                "chat-1",
                "Первый чат",
                [
                    self.make_message(
                        "message-1",
                        "user",
                        "Привет"
                    )
                ]
            )
        )

        self.repository.create_chat(
            self.make_chat("chat-2", "Второй чат")
        )

        result = self.repository.list_chats()

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["id"], "chat-1")
        self.assertEqual(result[0]["message_count"], 1)
        self.assertEqual(result[1]["message_count"], 0)

        self.assertNotIn("messages", result[0])

    def test_get_chat_and_active_chat_id(self):

        chat = self.make_chat("chat-1", "Мой чат")

        self.repository.create_chat(chat)

        loaded = self.repository.get_chat("chat-1")

        self.assertEqual(loaded, chat)
        self.assertEqual(
            self.repository.get_active_chat_id(),
            "chat-1"
        )

        self.assertIsNone(
            self.repository.get_chat("unknown")
        )

    def test_set_active_chat_id(self):

        self.repository.create_chat(
            self.make_chat("chat-1", "Первый")
        )

        self.repository.create_chat(
            self.make_chat("chat-2", "Второй"),
            activate=False
        )

        self.assertTrue(
            self.repository.set_active_chat_id("chat-2")
        )

        self.assertEqual(
            self.repository.get_active_chat_id(),
            "chat-2"
        )

        self.assertFalse(
            self.repository.set_active_chat_id("unknown")
        )

        self.assertTrue(
            self.repository.set_active_chat_id(None)
        )

        self.assertIsNone(
            self.repository.get_active_chat_id()
        )

    def test_create_chat_without_activating(self):

        first = self.make_chat("chat-1", "Первый")
        second = self.make_chat("chat-2", "Второй")

        self.repository.create_chat(first)

        self.repository.create_chat(
            second,
            activate=False
        )

        self.assertEqual(
            self.repository.get_active_chat_id(),
            "chat-1"
        )

        self.assertEqual(
            len(self.repository.list_chats()),
            2
        )

    def test_save_chat_updates_only_selected_chat(self):

        first = self.make_chat("chat-1", "Первый")
        second = self.make_chat("chat-2", "Второй")

        self.repository.create_chat(first)
        self.repository.create_chat(second, activate=False)

        first["title"] = "Изменённый первый чат"

        self.assertTrue(
            self.repository.save_chat(first)
        )

        self.assertEqual(
            self.repository.get_chat("chat-1")["title"],
            "Изменённый первый чат"
        )

        self.assertEqual(
            self.repository.get_chat("chat-2")["title"],
            "Второй"
        )

        self.assertFalse(
            self.repository.save_chat(
                self.make_chat("unknown", "Несуществующий")
            )
        )

    def test_delete_active_chat_sets_next_active(self):

        self.repository.create_chat(
            self.make_chat("chat-1", "Первый")
        )

        self.repository.create_chat(
            self.make_chat("chat-2", "Второй")
        )

        self.assertTrue(
            self.repository.delete_chat(
                "chat-2",
                next_active_chat_id="chat-1"
            )
        )

        self.assertEqual(
            self.repository.get_active_chat_id(),
            "chat-1"
        )

        self.assertIsNone(
            self.repository.get_chat("chat-2")
        )

    def test_delete_inactive_chat_preserves_active_chat(self):

        self.repository.create_chat(
            self.make_chat("chat-1", "Первый")
        )

        self.repository.create_chat(
            self.make_chat("chat-2", "Второй"),
            activate=False
        )

        self.assertTrue(
            self.repository.delete_chat("chat-2")
        )

        self.assertEqual(
            self.repository.get_active_chat_id(),
            "chat-1"
        )

    def test_search_matches_title_and_messages(self):

        self.repository.create_chat(
            self.make_chat(
                "chat-1",
                "Разработка Straße",
                [
                    self.make_message(
                        "message-1",
                        "user",
                        "Настройка Qwen"
                    ),
                    self.make_message(
                        "message-2",
                        "assistant",
                        "Ollama запускает модель"
                    )
                ]
            )
        )

        title_result = self.repository.search_chats("STRASSE")

        title_match = title_result["results"][0]["matches"][0]
        title_text = "Разработка Straße"

        expected_start = title_text.index("Straße")
        expected_end = expected_start + len("Straße")

        self.assertEqual(
            title_match["match_start"],
            expected_start
        )

        self.assertEqual(
            title_match["match_end"],
            expected_end
        )

        self.assertEqual(title_result["total_count"], 1)

        self.assertEqual(
            title_result["results"][0]["matches"][0]["field"],
            "title"
        )

        message_result = self.repository.search_chats("ollama")

        self.assertEqual(message_result["total_count"], 1)

        match = message_result["results"][0]["matches"][0]

        message_text = "Ollama запускает модель"

        self.assertEqual(
            match["match_start"],
            message_text.index("Ollama")
        )

        self.assertEqual(
            match["match_end"],
            message_text.index("Ollama") + len("Ollama")
        )

        self.assertEqual(match["message_id"], "message-2")
        self.assertEqual(match["role"], "assistant")
        self.assertIn("Ollama", match["snippet"])

    def test_search_can_filter_titles_and_messages(self):

        self.repository.create_chat(
            self.make_chat("chat-1", "Ollama настройка")
        )

        self.repository.create_chat(
            self.make_chat(
                "chat-2",
                "Другой чат",
                [
                    self.make_message(
                        "message-2",
                        "user",
                        "Проблема с Ollama"
                    )
                ]
            ),
            activate=False
        )

        title_result = self.repository.search_chats(
            "ollama",
            search_titles=True,
            search_messages=False
        )

        self.assertEqual(title_result["total_count"], 1)
        self.assertEqual(
            title_result["results"][0]["chat"]["id"],
            "chat-1"
        )

        message_result = self.repository.search_chats(
            "ollama",
            search_titles=False,
            search_messages=True
        )

        self.assertEqual(message_result["total_count"], 1)
        self.assertEqual(
            message_result["results"][0]["chat"]["id"],
            "chat-2"
        )

    def test_search_pagination_and_empty_query(self):

        for index in range(3):

            self.repository.create_chat(
                self.make_chat(
                    f"chat-{index}",
                    f"Python проект {index}"
                ),
                activate=index == 0
            )

        result = self.repository.search_chats(
            "python",
            limit=1,
            offset=1
        )

        self.assertEqual(result["total_count"], 3)
        self.assertEqual(result["limit"], 1)
        self.assertEqual(result["offset"], 1)
        self.assertEqual(len(result["results"]), 1)

        self.assertEqual(
            result["results"][0]["chat"]["id"],
            "chat-1"
        )

        empty_result = self.repository.search_chats("   ")

        self.assertEqual(empty_result["total_count"], 0)
        self.assertEqual(empty_result["results"], [])


if __name__ == "__main__":
    unittest.main()