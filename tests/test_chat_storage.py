import json
import tempfile
import unittest

from pathlib import Path

from application.services.chat_service import ChatService
from infrastructure.storage.json_chat_repository import JsonChatRepository


class ChatStorageTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.path = (
            Path(self.temp_dir.name) / "history.json"
        )

        self.repository = JsonChatRepository(
            file_path=self.path
        )

        self.service = ChatService(
            repository=self.repository
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_create_chat(self):

        chat = self.service.create_chat()

        self.assertEqual(chat["title"], "Новый чат")
        self.assertEqual(chat["title_source"], "default")
        self.assertTrue(chat["id"])

        loaded = self.repository.load()

        self.assertEqual(len(loaded["chats"]), 1)

    def test_add_message_has_unique_id(self):

        chat = self.service.create_chat()

        first = self.service.add_message(
            chat["id"],
            "user",
            "Первый запрос"
        )

        second = self.service.add_message(
            chat["id"],
            "assistant",
            "Первый ответ"
        )

        chat = self.service.get_chat(chat["id"])

        self.assertNotEqual(first["id"], second["id"])

        self.assertEqual(
            len(chat["messages"]),
            2
        )

        self.assertEqual(
            chat["title"],
            "Новый чат"
        )

    def test_manual_title_cannot_be_overwritten(self):

        chat = self.service.create_chat()

        self.service.rename_chat(
            chat["id"],
            "Моё название"
        )

        result = self.service.set_generated_title(
            chat["id"],
            "Название от модели"
        )

        chat = self.service.get_chat(chat["id"])

        self.assertFalse(result)

        self.assertEqual(
            chat["title"],
            "Моё название"
        )

        self.assertEqual(
            chat["title_source"],
            "manual"
        )

    def test_generated_title_can_be_set_once(self):

        chat = self.service.create_chat()

        result = self.service.set_generated_title(
            chat["id"],
            "Разработка голосового помощника"
        )

        self.assertTrue(result)

        self.assertFalse(
            self.service.set_generated_title(
                chat["id"],
                "Другое название"
            )
        )

        chat = self.service.get_chat(chat["id"])

        self.assertEqual(
            chat["title"],
            "Разработка голосового помощника"
        )

    def test_legacy_history_migration(self):

        legacy_data = {
            "active_chat_id": "old-chat",
            "chats": [
                {
                    "id": "old-chat",
                    "title": "Старый диалог",
                    "messages": [
                        {
                            "role": "user",
                            "content": "Привет"
                        },
                        {
                            "role": "assistant",
                            "content": "Здравствуйте"
                        }
                    ]
                }
            ]
        }

        with open(self.path, "w", encoding="utf-8") as file:
            json.dump(legacy_data, file, ensure_ascii=False)

        repository = JsonChatRepository(self.path)

        history = repository.load()

        chat = history["chats"][0]

        self.assertEqual(chat["title"], "Старый диалог")
        self.assertEqual(chat["title_source"], "manual")

        self.assertTrue(chat["messages"][0]["id"])
        self.assertTrue(chat["messages"][1]["id"])

        self.assertEqual(
            history["schema_version"],
            2
        )

        # После повторной загрузки ID должны сохраняться.
        first_message_id = chat["messages"][0]["id"]

        second_load = repository.load()

        self.assertEqual(
            second_load["chats"][0]["messages"][0]["id"],
            first_message_id
        )


if __name__ == "__main__":
    unittest.main()