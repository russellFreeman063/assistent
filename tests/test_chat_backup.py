import json
import tempfile
import unittest

from datetime import datetime, timezone
from pathlib import Path

from application.services.chat_backup_service import (
    ChatBackupError,
    ChatBackupService,
)
from application.services.chat_service import ChatService
from infrastructure.backups.json_chat_backup_codec import (
    JsonChatBackupCodec,
)
from infrastructure.storage.json_chat_repository import JsonChatRepository


class ChatBackupTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.history_path = self.root / "history.json"
        self.backup_dir = self.root / "backups"
        self.backup_dir.mkdir()

        self.repository = JsonChatRepository(
            self.history_path
        )

        self.chat_service = ChatService(
            self.repository
        )

        self.codec = JsonChatBackupCodec()

        self.backup_service = ChatBackupService(
            chat_service=self.chat_service,
            codec=self.codec,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_populated_chat(self):

        chat = self.chat_service.create_chat()

        self.chat_service.rename_chat(
            chat["id"],
            "Рабочий диалог"
        )

        first = self.chat_service.add_message(
            chat["id"],
            "user",
            "Первый запрос"
        )

        second = self.chat_service.add_message(
            chat["id"],
            "assistant",
            "Первый ответ"
        )

        return chat, first, second

    def test_export_and_import_creates_new_chat_with_new_ids(self):

        chat, first, second = self.create_populated_chat()

        original = self.chat_service.get_chat(chat["id"])

        backup_path = self.backup_dir / "roundtrip.chatbackup.json"

        exported_path = self.backup_service.export_chat(
            chat["id"],
            backup_path,
        )

        self.assertEqual(exported_path, backup_path)
        self.assertTrue(backup_path.exists())

        backup_data = json.loads(
            backup_path.read_text(encoding="utf-8")
        )

        self.assertEqual(
            backup_data["format"],
            "local-voice-assistant-chat"
        )

        self.assertEqual(
            backup_data["format_version"],
            1
        )

        self.assertEqual(
            backup_data["chat"]["id"],
            chat["id"]
        )

        imported = self.backup_service.import_chat(
            backup_path
        )

        self.assertNotEqual(imported["id"], original["id"])

        self.assertEqual(
            imported["title"],
            original["title"]
        )

        self.assertEqual(
            imported["title_source"],
            original["title_source"]
        )

        self.assertEqual(
            [message["role"] for message in imported["messages"]],
            ["user", "assistant"]
        )

        self.assertEqual(
            [message["content"] for message in imported["messages"]],
            ["Первый запрос", "Первый ответ"]
        )

        original_message_ids = {
            first["id"],
            second["id"],
        }

        imported_message_ids = {
            message["id"]
            for message in imported["messages"]
        }

        self.assertTrue(
            original_message_ids.isdisjoint(imported_message_ids)
        )

        self.assertEqual(
            self.repository.get_active_chat_id(),
            imported["id"]
        )

        self.assertEqual(
            len(self.chat_service.get_chats()),
            2
        )

        # Исходный чат не изменился.
        reloaded_original = self.chat_service.get_chat(original["id"])

        self.assertEqual(
            reloaded_original["messages"],
            original["messages"]
        )

    def test_suggested_filename_is_safe(self):

        chat = self.chat_service.create_chat()

        self.chat_service.rename_chat(
            chat["id"],
            'Отчёт: "проект"/новый? *'
        )

        filename = self.backup_service.get_suggested_filename(
            chat["id"],
            now=datetime(
                2026,
                12,
                14,
                15,
                30,
                45,
                tzinfo=timezone.utc,
            ),
        )

        self.assertTrue(
            filename.startswith("2026-12-14_15-30-45_")
        )

        self.assertTrue(
            filename.endswith(".chatbackup.json")
        )

        for character in '<>:"/\\|?*':
            self.assertNotIn(character, filename)

    def test_export_unknown_chat_fails(self):

        path = self.backup_dir / "unknown.chatbackup.json"

        with self.assertRaises(ChatBackupError):
            self.backup_service.export_chat(
                "unknown-chat",
                path,
            )

        self.assertFalse(path.exists())

    def test_import_rejects_unknown_format(self):

        chat, _, _ = self.create_populated_chat()

        backup_path = self.backup_dir / "wrong_format.json"

        self.backup_service.export_chat(
            chat["id"],
            backup_path,
        )

        backup_data = json.loads(
            backup_path.read_text(encoding="utf-8")
        )

        backup_data["format"] = "unknown-format"

        backup_path.write_text(
            json.dumps(backup_data, ensure_ascii=False),
            encoding="utf-8",
        )

        original_count = len(self.chat_service.get_chats())

        with self.assertRaises(ChatBackupError):
            self.backup_service.import_chat(backup_path)

        self.assertEqual(
            len(self.chat_service.get_chats()),
            original_count
        )

    def test_import_rejects_unsupported_version(self):

        chat, _, _ = self.create_populated_chat()

        backup_path = self.backup_dir / "wrong_version.json"

        self.backup_service.export_chat(
            chat["id"],
            backup_path,
        )

        backup_data = json.loads(
            backup_path.read_text(encoding="utf-8")
        )

        backup_data["format_version"] = 999

        backup_path.write_text(
            json.dumps(backup_data, ensure_ascii=False),
            encoding="utf-8",
        )

        original_count = len(self.chat_service.get_chats())

        with self.assertRaises(ChatBackupError):
            self.backup_service.import_chat(backup_path)

        self.assertEqual(
            len(self.chat_service.get_chats()),
            original_count
        )

    def test_import_rejects_invalid_message_role(self):

        chat, _, _ = self.create_populated_chat()

        backup_path = self.backup_dir / "invalid_message.json"

        self.backup_service.export_chat(
            chat["id"],
            backup_path,
        )

        backup_data = json.loads(
            backup_path.read_text(encoding="utf-8")
        )

        backup_data["chat"]["messages"][0]["role"] = "system"

        backup_path.write_text(
            json.dumps(backup_data, ensure_ascii=False),
            encoding="utf-8",
        )

        original_count = len(self.chat_service.get_chats())

        with self.assertRaises(ChatBackupError):
            self.backup_service.import_chat(backup_path)

        self.assertEqual(
            len(self.chat_service.get_chats()),
            original_count
        )

    def test_import_rejects_malformed_json(self):

        backup_path = self.backup_dir / "broken.json"

        backup_path.write_text(
            "{invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(ChatBackupError):
            self.backup_service.import_chat(backup_path)

        self.assertEqual(
            len(self.chat_service.get_chats()),
            0
        )


if __name__ == "__main__":
    unittest.main()